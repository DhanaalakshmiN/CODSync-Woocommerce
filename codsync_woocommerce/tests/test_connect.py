"""WooCommerce one-click connection and health checks; HTTP calls are mocked, no real store."""

from unittest.mock import MagicMock, patch
from urllib.parse import parse_qs, urlsplit

import frappe

from codsync_woocommerce.codsync_woocommerce import connect
from codsync_woocommerce.tests.doctype_case import DocTypeCase

KEY = "ck_" + "a" * 40
SECRET = "cs_" + "b" * 40


def response(status=200, body=None):
	mock = MagicMock(status_code=status)
	mock.json.return_value = body if body is not None else []
	return mock


class TestConnect(DocTypeCase):
	prefix = "WCCON"

	def setUp(self):
		super().setUp()
		self.fx.set_settings(store_url="https://shop.example.test", enabled=0)

	def start(self):
		result = connect.start_connect()
		token = parse_qs(urlsplit(result["authorize_url"]).query)["user_id"][0]
		return result, token

	def payload(self, token, **overrides):
		return {
			"user_id": token,
			"consumer_key": KEY,
			"consumer_secret": SECRET,
			"key_permissions": "read_write",
			**overrides,
		}

	def test_authorize_url_requests_read_write_and_stores_one_time_token(self):
		result, token = self.start()
		self.assertTrue(result["authorize_url"].startswith("https://shop.example.test/wc-auth/v1/authorize?"))
		query = parse_qs(urlsplit(result["authorize_url"]).query)
		self.assertEqual(query["scope"], ["read_write"])
		self.assertIsNotNone(frappe.cache.get_value(connect._token_key(token)))

	def test_start_rejects_plain_http_store(self):
		self.fx.set_settings(store_url="http://shop.example.test")
		with self.assertRaises(frappe.ValidationError):
			connect.start_connect()

	def test_successful_connect_saves_keys_and_registers_three_webhooks(self):
		_, token = self.start()
		with patch("requests.request") as request:
			request.side_effect = lambda method, *a, **k: response(201 if method == "POST" else 200)
			result = connect._complete_connection(self.payload(token))
		self.assertEqual(result, {"status": "connected"})
		conn = frappe.get_doc("WC Store Connection")
		self.assertEqual(conn.enabled, 1)
		self.assertEqual(conn.get_password("woo_consumer_key"), KEY)
		self.assertTrue(conn.get_password("webhook_secret"))
		methods = [c.args[0] for c in request.call_args_list]
		self.assertEqual(methods, ["GET", "POST", "POST", "POST"])

	def test_token_cannot_be_reused(self):
		_, token = self.start()
		with patch("requests.request", return_value=response(201)):
			connect._complete_connection(self.payload(token))
		second = connect._complete_connection(self.payload(token))
		self.assertIn("error", second)

	def test_read_only_grant_is_rejected_before_any_request(self):
		_, token = self.start()
		with patch("requests.request") as request:
			result = connect._complete_connection(self.payload(token, key_permissions="read"))
		self.assertIn("error", result)
		request.assert_not_called()
		self.assertEqual(frappe.get_doc("WC Store Connection").enabled, 0)

	def test_failed_webhook_setup_leaves_store_disabled(self):
		_, token = self.start()
		with patch("requests.request") as request:
			request.side_effect = lambda method, *a, **k: response(500 if method == "POST" else 200)
			result = connect._complete_connection(self.payload(token))
		self.assertIn("error", result)
		self.assertEqual(frappe.get_doc("WC Store Connection").enabled, 0)

	def test_health_check_reports_missing_webhooks_without_secrets(self):
		conn = frappe.get_doc("WC Store Connection")
		conn.woo_consumer_key = KEY
		conn.woo_consumer_secret = SECRET
		conn.save(ignore_permissions=True)
		with patch("requests.get", return_value=response(200, [])), patch(
			"requests.request", return_value=response(200, [])
		):
			out = connect.health_check()
		checks = {item["check"]: item for item in out["checks"]}
		self.assertFalse(out["overall"])
		self.assertFalse(checks["Order webhooks"]["ok"])
		self.assertIn("order.created", checks["Order webhooks"]["detail"])
		self.assertNotIn(KEY, str(out))
		self.assertNotIn(SECRET, str(out))
