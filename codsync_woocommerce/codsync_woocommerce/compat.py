"""Compatibility helpers so the app runs on Frappe v16 as well as v17+."""

import frappe


def get_docs(doctype, filters=None, *, order_by="creation asc", limit=None, limit_start=0):
	"""Return full Documents matching `filters`.

	Uses `frappe.get_docs` when the running Frappe has it (v17+); otherwise
	looks up matching names with `frappe.get_all` and loads each one.
	"""
	if hasattr(frappe, "get_docs"):
		return frappe.get_docs(
			doctype, filters=filters, order_by=order_by, limit=limit, limit_start=limit_start
		)

	names = frappe.get_all(
		doctype,
		filters=filters,
		order_by=order_by,
		limit_page_length=limit or 0,
		limit_start=limit_start,
		pluck="name",
	)
	return [frappe.get_doc(doctype, name) for name in names]
