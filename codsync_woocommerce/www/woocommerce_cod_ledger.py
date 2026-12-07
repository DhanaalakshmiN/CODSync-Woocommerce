from pathlib import Path

import frappe

from codsync_woocommerce.codsync_woocommerce.ui_api import READ_ROLES

no_cache = 1


def get_context(context):
	if frappe.session.user == "Guest":
		frappe.local.flags.redirect_location = "/login?redirect-to=/woocommerce-cod-ledger/"
		raise frappe.Redirect

	if not set(frappe.get_roles()).intersection(READ_ROLES):
		raise frappe.PermissionError(frappe._("You need a CODSync WooCommerce role to open COD Ledger"))

	assets = Path(frappe.get_app_path("codsync_woocommerce", "public", "frontend"))
	context.title = "CODSync for WooCommerce"
	context.show_sidebar = False
	context.js_version = (assets / "app.js").stat().st_mtime_ns
	context.css_version = (assets / "app.css").stat().st_mtime_ns
