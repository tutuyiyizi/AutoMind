import { createRouter, createWebHistory } from "vue-router";
import { useAppStore } from "@/stores/appStore";

const router = createRouter({
  history: createWebHistory(),
  routes: [
    {
      path: "/",
      name: "home",
      component: () => import("@/views/HomeView.vue"),
      meta: { title: "智能选车首页" },
    },
    {
      path: "/chat/:sessionId?",
      name: "chat",
      component: () => import("@/views/ChatView.vue"),
      meta: { title: "AI 智能体对话" },
    },
    {
      path: "/vehicles",
      name: "vehicles",
      component: () => import("@/views/VehiclesView.vue"),
      meta: { title: "车型数据库" },
    },
    {
      path: "/vehicles/:id/explore",
      name: "explore",
      component: () => import("@/views/ExploreView.vue"),
      meta: { title: "3D 车型探索" },
    },
    {
      path: "/compare",
      name: "compare",
      component: () => import("@/views/CompareView.vue"),
      meta: { title: "车型对比中心" },
    },
    {
      path: "/calculator",
      name: "calculator",
      component: () => import("@/views/CalculatorView.vue"),
      meta: { title: "用车成本计算器" },
    },
    {
      path: "/knowledge",
      name: "knowledge",
      component: () => import("@/views/KnowledgeView.vue"),
      meta: { title: "知识库管理中心", requiresAdmin: true },
    },
    {
      path: "/rag-lab",
      name: "rag-lab",
      component: () => import("@/views/RagLabView.vue"),
      meta: { title: "RAG 检索实验室", requiresAdmin: true },
    },
  ],
});

router.beforeEach((to) => {
  if (to.meta?.requiresAdmin) {
    const store = useAppStore();
    if (!store.isAdmin) {
      store.pendingAdminRoute = to.fullPath;
      store.adminDialogOpen = true;
      return { path: "/" };
    }
  }
  return true;
});

export default router;
