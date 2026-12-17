<template>
  <router-view v-if="route.name === 'explore'" :key="route.fullPath" />
  <div v-else class="am-shell">
    <LandscapeEffects />
    <aside class="am-sidebar" :class="{ collapsed }">
      <div class="am-brand" @click="router.push('/')">
        <div class="am-logo-mark">
          <CarFront :size="19" />
        </div>
        <div v-if="!collapsed" class="am-brand-text">
          <div class="am-brand-name">智驾优选</div>
          <div class="am-brand-sub">AutoMind AI</div>
        </div>
      </div>

      <div class="am-nav-group">
        <button
          v-for="item in userNavItems"
          :key="item.path"
          class="am-nav-item"
          :class="{ active: isActive(item.path) }"
          @click="router.push(item.path)"
          :aria-label="item.label"
          :aria-current="isActive(item.path) ? 'page' : undefined"
          :title="collapsed ? item.label : undefined"
        >
          <component :is="item.icon" :size="18" class="am-nav-icon" />
          <span v-if="!collapsed" class="am-nav-label">{{ item.label }}</span>
          <span
            v-if="!collapsed && item.badge && item.badge() > 0"
            class="am-nav-badge tabular-nums"
          >
            {{ item.badge() }}
          </span>
        </button>

        <!-- 管理员专属导航（仅在管理员模式解锁后显示） -->
        <template v-if="store.isAdmin">
          <div v-if="!collapsed" class="am-nav-divider">
            <span>管理员功能</span>
          </div>
          <button
            v-for="item in adminNavItems"
            :key="item.path"
            class="am-nav-item"
            :class="{ active: isActive(item.path) }"
            @click="router.push(item.path)"
            :aria-label="item.label"
            :aria-current="isActive(item.path) ? 'page' : undefined"
            :title="collapsed ? item.label : undefined"
          >
            <component :is="item.icon" :size="18" class="am-nav-icon" />
            <span v-if="!collapsed" class="am-nav-label">{{ item.label }}</span>
          </button>
        </template>
      </div>

      <div class="am-sidebar-footer">
        <!-- 用户模式 / 管理员模式切换入口 -->
        <button
          v-if="!store.isAdmin"
          class="am-mode-btn"
          @click="openAdminDialog"
          title="输入管理员密钥进入管理员模式"
        >
          <Shield :size="15" class="am-nav-icon" />
          <span v-if="!collapsed" class="am-mode-text">管理员模式</span>
          <span v-if="!collapsed" class="am-mode-pill user">用户模式</span>
        </button>
        <button
          v-else
          class="am-mode-btn admin"
          @click="handleExitAdmin"
          title="点击退出管理员模式，返回普通用户模式"
        >
          <ShieldCheck :size="15" class="am-nav-icon" />
          <span v-if="!collapsed" class="am-mode-text">退出管理员</span>
          <span v-if="!collapsed" class="am-mode-pill admin">已解锁</span>
        </button>

        <div
          v-if="!collapsed && store.kbStatus"
          class="am-kb-mini"
          :class="{ clickable: store.isAdmin }"
          @click="store.isAdmin && router.push('/knowledge')"
        >
          <div class="am-kb-row">
            <span class="am-dot" :class="store.kbStatus.status"></span>
            <span class="am-kb-title">知识库就绪</span>
          </div>
          <div class="am-kb-stats tabular-nums">
            {{ store.kbStatus.vehicle_count }} 车型 · {{ store.kbStatus.document_count }} 文档 ·
            {{ store.kbStatus.vector_count }} 向量
          </div>
        </div>
        <button class="am-collapse-btn" @click="collapsed = !collapsed" title="折叠或展开导航">
          <PanelLeftClose v-if="!collapsed" :size="16" />
          <PanelLeftOpen v-else :size="16" />
          <span v-if="!collapsed">收起侧栏</span>
        </button>
      </div>
    </aside>

    <div class="am-main-wrap">
      <header class="am-topbar">
        <div class="am-topbar-left">
          <span class="am-route-title">{{ currentTitle }}</span>
          <span class="am-tag-pill">RAG + Autonomous Agent</span>
        </div>
        <div class="am-topbar-right">
          <el-dropdown trigger="click" :persistent="false" @command="store.applyTheme">
            <el-button size="small" class="am-theme-btn" :aria-label="'切换主题，当前为' + themeName">
              <span class="am-theme-swatch" aria-hidden="true"></span>
              {{ themeName }}
            </el-button>
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item v-for="item in showroomThemes" :key="item.id" :command="item.id">
                  <span class="am-theme-choice" :aria-current="store.theme === item.id">
                    <span class="am-theme-preview" :data-theme="item.id" aria-hidden="true"></span>
                    {{ item.name }}
                    <Check v-if="store.theme === item.id" :size="16" aria-hidden="true" />
                  </span>
                </el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
          <el-button size="small" @click="store.modelSettingsOpen = true">
            <span
              class="am-cfg-dot"
              :class="store.modelConfig?.api_key_configured ? 'ok' : 'warn'"
            ></span>
            <KeyRound :size="13" style="margin-right: 5px" />
            模型配置
          </el-button>
          <el-button size="small" @click="favDrawerOpen = true">
            <Heart :size="14" style="margin-right: 5px" />
            我的收藏 ({{ store.favoriteIds.length }})
          </el-button>
          <el-button size="small" @click="router.push('/compare')">
            <GitCompareArrows :size="14" style="margin-right: 5px" />
            车型对比 ({{ store.compareIds.length }})
          </el-button>
          <el-button type="primary" size="small" @click="startNewChat">
            <MessageSquarePlus :size="14" style="margin-right: 5px" />
            新建选车对话
          </el-button>
        </div>
      </header>

      <main class="am-content">
        <router-view v-slot="{ Component }">
          <Transition name="am-page-fade" mode="out-in">
            <component :is="Component" />
          </Transition>
        </router-view>
      </main>
    </div>

    <FavoritesDrawer v-model="favDrawerOpen" />
    <ModelSettingsDialog />

    <!-- 管理员模式密钥验证弹窗 -->
    <el-dialog
      v-model="store.adminDialogOpen"
      title="进入管理员模式"
      width="420px"
      :close-on-click-modal="true"
      @open="onAdminDialogOpen"
    >
      <div class="adm-dialog-body">
        <div class="adm-tip">
          <Shield :size="15" />
          <span>「知识库管理」与「RAG 检索实验室」仅限管理员使用，请输入管理员密钥解锁。</span>
        </div>
        <el-input
          ref="adminInputRef"
          v-model="adminPasscode"
          type="password"
          show-password
          clearable
          placeholder="请输入管理员密钥"
          @keydown.enter.prevent="submitAdminPasscode"
        />
        <div v-if="adminError" class="adm-error">{{ adminError }}</div>
      </div>
      <template #footer>
        <el-button @click="closeAdminDialog">取消</el-button>
        <el-button type="primary" :loading="adminVerifying" @click="submitAdminPasscode">
          验证并进入
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onMounted, ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import { ElMessage } from "element-plus";
import {
  Calculator,
  CarFront,
  Database,
  FlaskConical,
  GitCompareArrows,
  Heart,
  Home,
  KeyRound,
  Library,
  MessageSquare,
  MessageSquarePlus,
  Check,
  PanelLeftClose,
  PanelLeftOpen,
  Shield,
  ShieldCheck,
} from "lucide-vue-next";
import { showroomThemes, useAppStore } from "@/stores/appStore";
import FavoritesDrawer from "@/components/FavoritesDrawer.vue";
import LandscapeEffects from "@/components/LandscapeEffects.vue";
import ModelSettingsDialog from "@/components/ModelSettingsDialog.vue";

const router = useRouter();
const route = useRoute();
const store = useAppStore();
const collapsed = ref(false);
const favDrawerOpen = ref(false);
const adminPasscode = ref("");
const adminError = ref("");
const adminVerifying = ref(false);
const adminInputRef = ref<any>(null);

const themeName = computed(() => showroomThemes.find(({ id }) => id === store.theme)?.name);

const userNavItems = [
  { path: "/", label: "智能选车首页", icon: Home },
  { path: "/chat", label: "AI 智能体对话", icon: MessageSquare },
  { path: "/vehicles", label: "车型数据库", icon: Database },
  { path: "/compare", label: "车型对比中心", icon: GitCompareArrows, badge: () => store.compareIds.length },
  { path: "/calculator", label: "用车成本计算", icon: Calculator },
];

const adminNavItems = [
  { path: "/knowledge", label: "知识库管理", icon: Library },
  { path: "/rag-lab", label: "RAG 检索实验室", icon: FlaskConical },
];

function openAdminDialog() {
  adminPasscode.value = "";
  adminError.value = "";
  store.adminDialogOpen = true;
}

function onAdminDialogOpen() {
  adminPasscode.value = "";
  adminError.value = "";
  nextTick(() => adminInputRef.value?.focus?.());
}

function closeAdminDialog() {
  store.adminDialogOpen = false;
  store.pendingAdminRoute = null;
}

async function submitAdminPasscode() {
  const code = adminPasscode.value.trim();
  if (!code) {
    adminError.value = "请输入管理员密钥";
    return;
  }
  adminVerifying.value = true;
  adminError.value = "";
  try {
    const res = await store.verifyAndEnterAdmin(code);
    if (res.ok) {
      store.adminDialogOpen = false;
      ElMessage.success("已进入管理员模式，知识库管理与 RAG 检索实验室已解锁");
      const target = store.pendingAdminRoute;
      store.pendingAdminRoute = null;
      if (target) {
        router.push(target);
      }
    } else {
      adminError.value = res.message || "管理员密钥错误，请重新输入";
    }
  } catch (e: any) {
    adminError.value = e.message || "校验失败，请检查后端服务状态";
  } finally {
    adminVerifying.value = false;
  }
}

function handleExitAdmin() {
  store.exitAdminMode();
  ElMessage.info("已退出管理员模式，切换回普通用户模式");
  if (route.meta?.requiresAdmin) {
    router.replace("/");
  }
}

const currentTitle = computed(() => (route.meta?.title as string) || "智驾优选 AutoMind");

function isActive(path: string) {
  if (path === "/") return route.path === "/";
  return route.path.startsWith(path);
}

function startNewChat() {
  router.push({ path: "/chat", query: { new: String(Date.now()) } });
}

onMounted(() => {
  store.refreshKbStatus();
  store.refreshModelConfig();
  store.refreshFavorites();
  store.refreshHistory();
});
</script>

<style scoped>
.am-shell {
  display: flex;
  height: 100vh;
  overflow: hidden;
  background: var(--am-bg);
}

.am-sidebar {
  width: 236px;
  flex-shrink: 0;
  background: linear-gradient(180deg, #090f1d 0%, #0d1629 100%);
  border-right: 1px solid rgba(148, 163, 184, 0.14);
  display: flex;
  flex-direction: column;
  padding: 16px 12px;
  transition: width 0.2s ease;
  color: #e2e8f0;
}

.am-sidebar.collapsed {
  width: 72px;
}

.am-brand {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 6px 8px 16px;
  cursor: pointer;
  border-bottom: 1px solid rgba(148, 163, 184, 0.14);
  margin-bottom: 12px;
}

.am-logo-mark {
  width: 36px;
  height: 36px;
  border-radius: 10px;
  background: linear-gradient(135deg, #2563eb 0%, #1d4ed8 100%);
  box-shadow: 0 6px 16px rgba(37, 99, 235, 0.35);
  color: #ffffff;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.am-brand-name {
  font-size: 16px;
  font-weight: 750;
  color: #f8fafc;
  line-height: 1.2;
}

.am-brand-sub {
  font-size: 11px;
  color: #94a3b8;
  letter-spacing: 0.05em;
}

.am-nav-group {
  display: flex;
  flex-direction: column;
  gap: 4px;
  flex: 1;
}

.am-nav-item {
  display: flex;
  align-items: center;
  gap: 10px;
  width: 100%;
  border: none;
  background: transparent;
  padding: 10px 12px;
  border-radius: 10px;
  color: #94a3b8;
  font-size: 14px;
  font-weight: 500;
  cursor: pointer;
  transition: background-color .12s, color .12s, box-shadow .12s;
  text-align: left;
}

.am-nav-item.active {
  position: relative;
  background: rgba(37, 99, 235, 0.22);
  color: #ffffff;
  font-weight: 600;
}
.am-nav-item.active::before {
  content: "";
  position: absolute;
  left: 0;
  top: 8px;
  bottom: 8px;
  width: 3px;
  border-radius: 0 3px 3px 0;
  background: #60a5fa;
  box-shadow: 0 0 8px rgba(96, 165, 250, 0.7);
}

.am-nav-icon {
  flex-shrink: 0;
}

.am-nav-label {
  flex: 1;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.am-nav-badge {
  font-size: 11px;
  font-weight: 650;
  background: #2563eb;
  color: #fff;
  padding: 1px 7px;
  border-radius: 999px;
}

.am-nav-divider {
  margin: 10px 8px 4px;
  padding-top: 10px;
  border-top: 1px dashed rgba(148, 163, 184, 0.2);
  font-size: 11px;
  font-weight: 600;
  color: #64748b;
  letter-spacing: 0.05em;
}

.am-sidebar-footer {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding-top: 12px;
  border-top: 1px solid rgba(148, 163, 184, 0.14);
}

.am-mode-btn {
  display: flex;
  align-items: center;
  gap: 8px;
  width: 100%;
  padding: 8px 10px;
  border-radius: 9px;
  border: 1px solid rgba(148, 163, 184, 0.2);
  background: rgba(255, 255, 255, 0.04);
  color: #cbd5e1;
  font-size: 12.5px;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.15s;
}
.am-mode-btn:hover {
  border-color: rgba(96, 165, 250, 0.55);
  color: #ffffff;
  background: rgba(37, 99, 235, 0.18);
}
.am-mode-btn.admin {
  background: rgba(79, 70, 229, 0.22);
  border-color: rgba(129, 140, 248, 0.45);
  color: #e0e7ff;
}
.am-mode-btn.admin:hover {
  background: rgba(79, 70, 229, 0.34);
  border-color: #818cf8;
}
.am-mode-text {
  flex: 1;
  text-align: left;
  white-space: nowrap;
}
.am-mode-pill {
  font-size: 10.5px;
  padding: 1px 6px;
  border-radius: 999px;
  font-weight: 600;
}
.am-mode-pill.user {
  background: rgba(148, 163, 184, 0.2);
  color: #cbd5e1;
}
.am-mode-pill.admin {
  background: #6366f1;
  color: #ffffff;
}

.am-kb-mini {
  background: rgba(255, 255, 255, 0.04);
  border: 1px solid rgba(148, 163, 184, 0.15);
  border-radius: 10px;
  padding: 10px 11px;
  cursor: default;
}
.am-kb-mini.clickable {
  cursor: pointer;
}
.am-kb-mini.clickable:hover {
  border-color: rgba(96, 165, 250, 0.55);
}

.adm-dialog-body {
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.adm-tip {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  padding: 10px 12px;
  border-radius: 9px;
  background: var(--am-surface-soft);
  border: 1px solid var(--am-border);
  color: var(--am-ink-secondary);
  font-size: 12.5px;
  line-height: 1.5;
}
.adm-error {
  font-size: 12.5px;
  color: #f87171;
  font-weight: 500;
}

.am-kb-row {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  font-weight: 600;
  color: #e2e8f0;
}

.am-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: #94a3b8;
}
.am-dot.healthy {
  background: #10b981;
  box-shadow: 0 0 6px rgba(16, 185, 129, 0.6);
}
.am-dot.partial {
  background: #f59e0b;
}

.am-kb-stats {
  margin-top: 4px;
  font-size: 11.5px;
  color: #94a3b8;
}

.am-collapse-btn {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  border: 1px solid rgba(148, 163, 184, 0.18);
  background: rgba(255, 255, 255, 0.04);
  color: #94a3b8;
  padding: 7px 10px;
  border-radius: 8px;
  font-size: 12.5px;
  cursor: pointer;
  transition: all 0.15s;
}
.am-collapse-btn:hover {
  background: rgba(255, 255, 255, 0.09);
  color: #f8fafc;
}

.am-main-wrap {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
}

.am-topbar {
  height: 58px;
  flex-shrink: 0;
  background: var(--am-topbar-bg);
  border-bottom: 1px solid var(--am-border);
  padding: 0 24px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.am-topbar-left {
  display: flex;
  align-items: center;
  gap: 10px;
}

.am-route-title {
  font-size: 15px;
  font-weight: 650;
  color: var(--am-ink);
}

.am-tag-pill {
  font-size: 11px;
  font-weight: 600;
  color: var(--am-primary);
  background: var(--am-primary-soft);
  padding: 2px 8px;
  border-radius: 999px;
}

.am-topbar-right {
  display: flex;
  align-items: center;
  gap: 8px;
}

.am-cfg-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  margin-right: 6px;
  display: inline-block;
}
.am-cfg-dot.ok {
  background: var(--am-success);
}
.am-cfg-dot.warn {
  background: var(--am-warning);
}

.am-content {
  position: relative;
  flex: 1;
  overflow-y: auto;
  overflow-x: hidden;
  background-color: var(--am-bg);
}

.am-theme-swatch {
  display: inline-block;
  width: 9px;
  height: 9px;
  border-radius: 50%;
  margin-right: 6px;
  vertical-align: -1px;
  background: linear-gradient(140deg, var(--am-primary), var(--scene-tint) 48%, var(--am-surface-solid));
  box-shadow: 0 0 0 1px var(--am-accent-glow);
}
.am-theme-choice {
  display: grid;
  grid-template-columns: 68px 1fr 16px;
  align-items: center;
  gap: 14px;
  padding: 5px 0;
}
.am-theme-choice[aria-current="true"] {
  color: var(--am-primary);
  font-weight: 600;
}
.am-theme-preview {
  height: 38px;
  border-radius: 7px;
  box-shadow: inset 0 0 0 1px #ffffff2e;
  background: linear-gradient(0deg, var(--scene-tint), transparent 75%), var(--scene-photo) center / cover;
}

@media (max-width: 900px) {
  .am-sidebar {
    width: 68px;
  }
  .am-brand-text,
  .am-nav-label,
  .am-nav-badge,
  .am-kb-mini,
  .am-collapse-btn span {
    display: none;
  }
}
</style>
