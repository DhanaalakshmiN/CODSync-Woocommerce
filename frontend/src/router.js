import { createRouter, createWebHashHistory } from "vue-router";

// meta.pg is the page class (pg-<name>) the design CSS is scoped with; meta.nav highlights the sidebar item
const page = (name, path, comp, nav, extra = {}) => ({
	name,
	path,
	component: comp,
	meta: { pg: extra.pg || name, nav, title: extra.title || name },
});

export default createRouter({
	history: createWebHashHistory(),
	routes: [
		page("overview", "/", () => import("./pages/Overview.vue"), "overview"),
		page("orders", "/orders", () => import("./pages/Orders.vue"), "orders"),
		page("detail", "/orders/:id", () => import("./pages/OrderDetail.vue"), "orders"),
		page("shipments", "/shipments", () => import("./pages/Shipments.vue"), "shipments"),
		{ path: "/:rest(.*)*", redirect: "/" },
	],
	scrollBehavior: () => ({ top: 0 }),
});
