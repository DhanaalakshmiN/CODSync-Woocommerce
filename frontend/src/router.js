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
		{ path: "/:rest(.*)*", redirect: "/" },
	],
	scrollBehavior: () => ({ top: 0 }),
});
