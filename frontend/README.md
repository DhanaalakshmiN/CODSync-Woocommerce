# CODSync for WooCommerce frontend

Run `npm ci` and `npm run dev` from this directory.

- [Sample dashboard](http://localhost:5173/?preview=1#/) uses local fixtures. Live changes, file uploads, and exports require a Frappe session.
- [Live dashboard](http://codsync.localhost:5173/#/) uses the WooCommerce app's Frappe API. Sign in at `http://codsync.localhost:8000` with a user who has CODSync read access, then open the dashboard on the same hostname so the Frappe session cookie is available.

Vite forwards API requests to `http://codsync.localhost:8000` by default. Set `CODSYNC_FRAPPE_URL` before starting Vite to use a different backend. Keep the frontend and the login on the same hostname.

Run `npm run build` to generate the bundle served by Frappe at [the WooCommerce COD Ledger](http://codsync.localhost:8000/woocommerce-cod-ledger/). Build it after installing frontend dependencies and whenever the frontend changes.
