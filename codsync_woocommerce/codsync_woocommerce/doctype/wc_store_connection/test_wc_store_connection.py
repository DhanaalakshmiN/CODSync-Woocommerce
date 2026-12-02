"""Store settings lifecycle and whitelisted controller methods; no external requests."""

from unittest.mock import patch

import frappe

from codsync_woocommerce.tests.doctype_case import DocTypeCase

CONTROLLER = "codsync_woocommerce.codsync_woocommerce.doctype.wc_store_connection.wc_store_connection"


class TestStoreConnection(DocTypeCase):
	prefix = "DTSC"

	def setUp(self):
		super().setUp()
		self.fx.set_settings(platform="WooCommerce", store_url="test-shop.example.com")

	def test_base_currency_is_upper_cased_on_save(self):
		self.fx.set_settings(base_currency="inr")
		doc = frappe.get_doc("WC Store Connection")
		doc.base_currency = "usd"
		doc.save(ignore_permissions=True)
		self.assertEqual(doc.reload().base_currency, "USD")

	def test_blank_base_currency_falls_back_to_default(self):
		doc = frappe.get_doc("WC Store Connection")
		doc.base_currency = ""
		with patch(
			"codsync_woocommerce.codsync_woocommerce.currency.default_base_currency", return_value="INR"
		):
			doc.save(ignore_permissions=True)
		self.assertEqual(doc.reload().base_currency, "INR")

	def connection(self):
		return frappe.get_doc("WC Store Connection")

	def test_test_connection_returns_adapter_result(self):
		doc = self.connection()
		with patch(f"{CONTROLLER}.get_platform") as get_platform:
			get_platform.return_value.test_connection.return_value = (True, "Connected")
			self.assertEqual(
				doc.test_connection(), {"ok": True, "message": "Connected", "platform": "WooCommerce"}
			)
			get_platform.assert_called_once_with("WooCommerce")
			get_platform.return_value.test_connection.assert_called_once_with(doc)

	def test_unsupported_connection_returns_failure(self):
		doc = self.connection()
		with patch(f"{CONTROLLER}.get_platform") as get_platform:
			get_platform.return_value.test_connection.side_effect = NotImplementedError("Not supported")
			self.assertEqual(
				doc.test_connection(), {"ok": False, "message": "Not supported", "platform": "WooCommerce"}
			)

	def test_fetch_orders_returns_adapter_result(self):
		doc = self.connection()
		with patch(f"{CONTROLLER}.get_platform") as get_platform:
			get_platform.return_value.fetch_orders.return_value = {"created": 2}
			self.assertEqual(doc.fetch_orders(), {"created": 2})
			get_platform.return_value.fetch_orders.assert_called_once_with(doc)

	def test_unsupported_fetch_raises_validation_error(self):
		doc = self.connection()
		with patch(f"{CONTROLLER}.get_platform") as get_platform:
			get_platform.return_value.fetch_orders.side_effect = NotImplementedError("Not supported")
			with self.assertRaisesRegex(frappe.ValidationError, "Not supported"):
				doc.fetch_orders()

	def test_recalculation_returns_engine_result(self):
		doc = self.connection()
		with patch(
			"codsync_woocommerce.codsync_woocommerce.engine.recalculate_currency_amounts",
			return_value={"checked": 2},
		) as recalculate:
			self.assertEqual(doc.recalculate_currency_amounts(), {"checked": 2})
			recalculate.assert_called_once_with()

	def test_viewer_cannot_call_manager_methods(self):
		doc = self.connection()
		viewer = self.fx.make_user("CODSync WooCommerce Viewer")
		frappe.set_user(viewer)
		try:
			with (
				patch(f"{CONTROLLER}.get_platform") as get_platform,
				patch(
					"codsync_woocommerce.codsync_woocommerce.engine.recalculate_currency_amounts"
				) as recalculate,
			):
				for method in (doc.test_connection, doc.fetch_orders, doc.recalculate_currency_amounts):
					with self.subTest(method=method.__name__), self.assertRaises(frappe.PermissionError):
						method()
				get_platform.assert_not_called()
				recalculate.assert_not_called()
		finally:
			frappe.set_user("Administrator")
