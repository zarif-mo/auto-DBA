import {
  createRouter,
  createWebHistory,
  type RouteRecordRaw,
} from "vue-router";

const routes: RouteRecordRaw[] = [
  { path: "/", redirect: "/dashboard" },
  {
    path: "/dashboard",
    name: "dashboard",
    component: () => import("@/pages/DashboardPage.vue"),
  },
  {
    path: "/analyses/new",
    name: "analysis-new",
    component: () => import("@/pages/NewAnalysisPage.vue"),
  },
  {
    path: "/analyses/history",
    name: "analysis-history",
    component: () => import("@/pages/AnalysisHistoryPage.vue"),
  },
  {
    path: "/analyses/:analysisId",
    name: "analysis-detail",
    component: () => import("@/pages/AnalysisDetailPage.vue"),
  },
  {
    path: "/benchmark",
    name: "benchmark",
    component: () => import("@/pages/BenchmarkPage.vue"),
  },
  {
    path: "/connections",
    name: "connections",
    component: () => import("@/pages/ConnectionsPage.vue"),
  },
  {
    path: "/rules",
    name: "rules",
    component: () => import("@/pages/RulesPage.vue"),
  },
  {
    path: "/settings",
    name: "settings",
    component: () => import("@/pages/SettingsPage.vue"),
  },
  {
    path: "/about",
    name: "about",
    component: () => import("@/pages/AboutPage.vue"),
  },
];

export default createRouter({
  history: createWebHistory(),
  routes,
  scrollBehavior: () => ({ top: 0 }),
});
