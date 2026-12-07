"""WooCommerce one-click connection: /wc-auth authorize, webhook setup and health checks.

The merchant approves access on their own WooCommerce site. WooCommerce then posts the new
API keys to our callback. A one-time token, stored in the cache for 15 minutes, ties that
callback to a connection request that this app started.
"""

import hashlib
import secrets
from urllib.parse import urlencode

import frappe
import requests
from frappe import _
from frappe.utils import get_url, now_datetime

from codsync_woocommerce.codsync_woocommerce.platforms import get_platform
from codsync_woocommerce.codsync_woocommerce.platforms.base import get_creds, normalize_store_url
from codsync_woocommerce.codsync_woocommerce.platforms.woocommerce import WooCommerceError
from codsync_woocommerce.codsync_woocommerce.synclog import log_sync

TOKEN_TTL_SECONDS = 15 * 60
TOPICS = ("order.created", "order.updated", "order.deleted")
WEBHOOK_METHOD = "codsync_woocommerce.codsync_woocommerce.api.webhook"
CALLBACK_METHOD = "codsync_woocommerce.codsync_woocommerce.connect.callback"
MANAGER_ROLES = ("System Manager", "CODSync WooCommerce Manager")


def _token_key(token):
	return "codsync_wc_connect:" + hashlib.sha256(token.encode()).hexdigest()


def _method_url(method):
	return get_url("/api/method/" + method)


@frappe.whitelist(methods=["POST"])
def start_connect():
	"""Return the WooCommerce authorize URL for the merchant to approve.

	Read-write access is requested because WooCommerce only lets a key create webhooks
	when it has write permission.
	"""
	frappe.only_for(MANAGER_ROLES)
	conn = frappe.get_doc("WC Store Connection")
	try:
		store = normalize_store_url(conn.store_url)
	except ValueError as error:
		frappe.throw(str(error))
	token = secrets.token_urlsafe(32)
	frappe.cache.set_value(
		_token_key(token),
		{"store_url": store, "user": frappe.session.user},
		expires_in_sec=TOKEN_TTL_SECONDS,
	)
	query = urlencode(
		{
			"app_name": "CODSync WooCommerce",
			"scope": "read_write",
			"user_id": token,
			"return_url": get_url("/app/wc-store-connection"),
			"callback_url": _method_url(CALLBACK_METHOD),
		}
	)
	return {"authorize_url": f"{store}/wc-auth/v1/authorize?{query}"}


@frappe.whitelist(allow_guest=True, methods=["POST"])
def callback():
	"""Receives the API keys WooCommerce posts after the merchant approves access."""
	return _complete_connection(frappe.request.get_json(silent=True) or {})


def _complete_connection(payload):
	token = str(payload.get("user_id") or "")
	entry = frappe.cache.get_value(_token_key(token)) if token else None
	if token:
		frappe.cache.delete_value(_token_key(token))  # one-time use, even if the rest fails
	if not entry:
		frappe.response["http_status_code"] = 403
		return {"error": "Connection token is invalid, expired or already used"}

	key = str(payload.get("consumer_key") or "")
	secret = str(payload.get("consumer_secret") or "")
	if payload.get("key_permissions") != "read_write":
		frappe.response["http_status_code"] = 400
		return {"error": "Grant read/write access so CODSync can create order webhooks"}
	if not (key.startswith("ck_") and secret.startswith("cs_")):
		frappe.response["http_status_code"] = 400
		return {"error": "WooCommerce returned keys in an unexpected format"}

	conn = frappe.get_doc("WC Store Connection")
	conn.store_url = entry["store_url"]
	conn.woo_consumer_key = key
	conn.woo_consumer_secret = secret
	conn.webhook_secret = secrets.token_urlsafe(32)
	conn.enabled = 0
	conn.save(ignore_permissions=True)  # nosemgrep: verified one-time connection token

	try:
		register_webhooks(conn)
	except WooCommerceError as error:
		_record_result(conn, ok=False, message=str(error))
		frappe.response["http_status_code"] = 502
		return {"error": str(error)}

	conn.enabled = 1
	_record_result(conn, ok=True, message="Connected to WooCommerce and order webhooks are active")
	return {"status": "connected"}


def _record_result(conn, ok, message):
	conn.last_test_status = "Success" if ok else "Failed"
	conn.last_tested_on = now_datetime()
	conn.save(ignore_permissions=True)  # nosemgrep: verified one-time connection token
	log_sync("WooCommerce", "Connect Store", "Success" if ok else "Failed", error_message=None if ok else message)


def register_webhooks(conn):
	"""Replace any CODSync webhooks for this site so they use the newly generated secret."""
	delivery = _method_url(WEBHOOK_METHOD)
	secret = conn.get_password("webhook_secret")
	for hook in _wc_request(conn, "GET", "webhooks", params={"per_page": 100}):
		if hook.get("delivery_url") == delivery:
			_wc_request(conn, "DELETE", f"webhooks/{hook['id']}", params={"force": "true"})
	for topic in TOPICS:
		_wc_request(
			conn,
			"POST",
			"webhooks",
			body={
				"name": f"CODSync {topic}",
				"topic": topic,
				"delivery_url": delivery,
				"secret": secret,
				"status": "active",
			},
		)


def _wc_request(conn, method, resource, *, params=None, body=None):
	creds = get_creds(conn)
	if not creds["client_id"] or not creds["client_secret"]:
		raise WooCommerceError("API keys are not saved for this store")
	url = normalize_store_url(conn.store_url) + "/wp-json/wc/v3/" + resource
	try:
		response = requests.request(
			method,
			url,
			auth=(creds["client_id"], creds["client_secret"]),
			params=params,
			json=body,
			timeout=30,
			allow_redirects=False,
		)
	except requests.RequestException:
		raise WooCommerceError("WooCommerce request could not be completed") from None
	if not 200 <= response.status_code < 300:
		raise WooCommerceError(f"WooCommerce request failed (HTTP {response.status_code})")
	try:
		return response.json()
	except ValueError:
		raise WooCommerceError("WooCommerce returned an invalid JSON response") from None


def _webhook_status(conn):
	delivery = _method_url(WEBHOOK_METHOD)
	try:
		hooks = _wc_request(conn, "GET", "webhooks", params={"per_page": 100})
	except WooCommerceError as error:
		return False, str(error)
	active = {h.get("topic") for h in hooks if h.get("delivery_url") == delivery and h.get("status") == "active"}
	missing = [topic for topic in TOPICS if topic not in active]
	if missing:
		return False, "Missing active webhooks: " + ", ".join(missing)
	return True, "All order webhooks are active"


@frappe.whitelist(methods=["POST"])
def health_check():
	"""Connection health for the settings screen. Never returns API keys or secrets."""
	frappe.only_for(MANAGER_ROLES)
	conn = frappe.get_doc("WC Store Connection")
	creds = get_creds(conn)
	keys_ok = bool(creds["client_id"] and creds["client_secret"])
	https_ok = (conn.store_url or "").startswith("https://")

	api_ok, api_msg = (
		get_platform(conn.platform).test_connection(conn) if keys_ok else (False, _("API keys are not saved"))
	)
	webhook_ok, webhook_msg = _webhook_status(conn) if keys_ok else (False, _("API keys are not saved"))

	checks = [
		{"check": _("HTTPS store URL"), "ok": https_ok, "detail": "" if https_ok else _("Use an HTTPS store URL")},
		{"check": _("API keys saved"), "ok": keys_ok, "detail": ""},
		{"check": _("API access"), "ok": api_ok, "detail": api_msg},
		{"check": _("Order webhooks"), "ok": webhook_ok, "detail": webhook_msg},
		{
			"check": _("Order sync"),
			"ok": bool(conn.last_order_sync_gmt),
			"detail": "" if conn.last_order_sync_gmt else _("No order sync has run yet"),
		},
	]
	return {
		"overall": all(item["ok"] for item in checks),
		"checks": checks,
		"last_checked": str(now_datetime()),
	}
