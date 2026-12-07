import { demoCall } from "./demo";
import { toast } from "./store";

const METHOD = "/api/method/";
const UI = "codsync_woocommerce.codsync_woocommerce.ui_api.";

// CSRF token: injected by www/cod-ledger.html in production; in dev (or after it goes stale) it is
// fetched from the logged-in session via ui_api.csrf_token. Never sent empty.
let token = (window.CODSYNC && window.CODSYNC.csrf_token) || "";
let pending = null;

async function fetchToken() {
	const res = await fetch(METHOD + UI + "csrf_token", {
		credentials: "same-origin",
		headers: { Accept: "application/json" },
	});
	if (res.status === 401 || res.status === 403) throw sessionExpired();
	if (!res.ok) throw new Error(await errorText(res));
	token = (await res.json()).message;
	return token;
}
function refreshToken() {
	pending = pending || fetchToken().finally(() => (pending = null));
	return pending;
}
async function csrf() {
	return token || refreshToken();
}

export const preview = new URLSearchParams(location.search).get("preview") === "1";

let redirecting = false;
function sessionExpired() {
	if (!redirecting) {
		redirecting = true;
		toast("Sign in to Frappe to access the live dashboard.", "e");
	}
	const err = new Error("Session expired");
	err.status = 401;
	err.sessionExpired = true;
	return err;
}

// fetch with the session cookie and a valid CSRF token; one retry with a fresh token on CSRFTokenError
async function send(url, makeInit) {
	for (let attempt = 0; ; attempt++) {
		const init = makeInit();
		init.credentials = "same-origin";
		init.headers = { ...init.headers, "X-Frappe-CSRF-Token": await csrf() };
		const res = await fetch(url, init);
		if (res.ok) return res;
		const body = await res.clone().text();
		if (res.status === 400 && /CSRFTokenError|Invalid Request/.test(body) && attempt === 0) {
			token = "";
			await refreshToken();
			continue;
		}
		if (res.status === 401 || res.status === 403) {
			// a 403 can be a permission error, so only treat it as expiry when the session is really gone
			try {
				token = "";
				await refreshToken();
			} catch (e) {
				if (e.sessionExpired) throw e;
			}
		}
		return res;
	}
}

// Frappe reports errors in _server_messages (JSON list of JSON strings) or exception text.
async function errorText(res) {
	try {
		const body = await res.json();
		if (body._server_messages) {
			const msgs = JSON.parse(body._server_messages).map((m) => JSON.parse(m).message);
			return msgs.join(" ").replace(/<[^>]+>/g, "");
		}
		if (/PermissionError/.test(body.exception || ""))
			return "You do not have permission to do this.";
		if (body.exception)
			return String(body.exception).split(":").slice(1).join(":").trim() || body.exception;
	} catch (e) {
		/* fall through */
	}
	return `Request failed (${res.status})`;
}

export async function call(fn, args = {}, { silent = false } = {}) {
	if (preview) return demoCall(fn, args);
	const path = fn.includes(".") ? fn : UI + fn;
	const res = await send(METHOD + path, () => ({
		method: "POST",
		headers: { "Content-Type": "application/json", Accept: "application/json" },
		body: JSON.stringify(args),
	}));
	if (!res.ok) {
		const msg = await errorText(res);
		if (!silent) toast(msg, "e");
		const err = new Error(msg);
		err.status = res.status;
		throw err;
	}
	return (await res.json()).message;
}

export const api = new Proxy({}, { get: (_, fn) => (args, opts) => call(fn, args, opts) });

export async function upload(file) {
	if (preview) return demoCall("upload");
	const fd = new FormData();
	fd.append("file", file, file.name);
	fd.append("is_private", "1");
	fd.append("folder", "Home");
	const res = await send(METHOD + "upload_file", () => ({
		method: "POST",
		headers: { Accept: "application/json" },
		body: fd,
	}));
	if (!res.ok) {
		const msg = await errorText(res);
		toast(msg, "e");
		throw new Error(msg);
	}
	return (await res.json()).message; // { file_url, file_name, ... }
}

// Endpoints that answer with a file (report_download): fetch as blob and save.
export async function download(fn, args = {}) {
	if (preview) return demoCall("download");
	const res = await send(METHOD + UI + fn, () => ({
		method: "POST",
		headers: { "Content-Type": "application/json" },
		body: JSON.stringify(args),
	}));
	if (!res.ok) {
		const msg = await errorText(res);
		toast(msg, "e");
		throw new Error(msg);
	}
	const cd = res.headers.get("Content-Disposition") || "";
	const name =
		(cd.match(/filename="?([^";]+)"?/) || [])[1] ||
		`${args.key || "report"}.${args.fmt || "xlsx"}`;
	const url = URL.createObjectURL(await res.blob());
	const a = document.createElement("a");
	a.href = url;
	a.download = name;
	a.style.display = "none";
	document.body.appendChild(a); // Firefox ignores clicks on detached links
	a.click();
	a.remove();
	setTimeout(() => URL.revokeObjectURL(url), 1000); // revoking at once can cancel the save
}

// Report CSV: plain GET navigation, the browser saves the attachment itself (no fetch/blob to block).
export async function downloadReportCsv(name, filters) {
	if (preview) return demoCall("downloadReportCsv");
	const q = new URLSearchParams({ name, filters: JSON.stringify(filters) });
	const url = `${METHOD}${UI}report_csv?${q}`;
	return window.location.assign(url);
}
