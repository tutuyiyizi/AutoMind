import { defineStore } from "pinia";
import { ref } from "vue";
import { ElMessage } from "element-plus";
import { api } from "@/api/client";

export const showroomThemes = [
  { id: "snow", name: "雪山暮色" },
  { id: "forest", name: "雾隐松林" },
  { id: "aurora", name: "极夜微光" },
  { id: "dunes", name: "琥珀沙丘" },
  { id: "coast", name: "碧海潮汐" },
] as const;
export type ShowroomTheme = (typeof showroomThemes)[number]["id"];

export const useAppStore = defineStore("app", () => {
  const kbStatus = ref<any>(null);
  const modelConfig = ref<any>(null);
  const modelSettingsOpen = ref(false);
  // 旧主题下架后，历史选择和无效值统一回退到雪山暮色。
  const savedTheme = localStorage.getItem("automind_theme");
  const initialTheme = showroomThemes.find(({ id }) => id === savedTheme);
  const theme = ref<ShowroomTheme>(initialTheme?.id ?? "snow");
  const isAdmin = ref<boolean>(sessionStorage.getItem("automind_admin_mode") === "1");
  const adminDialogOpen = ref(false);
  const pendingAdminRoute = ref<string | null>(null);

  function applyTheme(t: ShowroomTheme) {
    theme.value = t;
    localStorage.setItem("automind_theme", t);
    if (typeof document !== "undefined") {
      document.documentElement.classList.add("dark");
      document.documentElement.dataset.theme = t;
    }
  }

  // 初始化即同步主题类名到 <html>，避免首帧闪烁
  applyTheme(theme.value);
  const compareIds = ref<string[]>(
    JSON.parse(localStorage.getItem("automind_compare_ids") || '["geely_galaxy_e5_2024_530_tansuo_plus","byd_song_plus_dmi_2025_112_zunrong","changan_deepal_s07_2024_215max_erev"]')
  );
  const favoriteIds = ref<string[]>([]);
  const favorites = ref<any[]>([]);
  const historyList = ref<any[]>([]);
  const pendingPrompt = ref<string>("");
  const activeChatSessionId = ref<string | null>(
    sessionStorage.getItem("automind_active_session_id") || null
  );
  const activeChatMessages = ref<any[]>([]);
  const activeChatProfile = ref<any>(null);

  function setActiveChatSessionId(sid: string | null) {
    activeChatSessionId.value = sid;
    if (sid) {
      sessionStorage.setItem("automind_active_session_id", sid);
    } else {
      sessionStorage.removeItem("automind_active_session_id");
    }
  }

  function clearActiveChat() {
    setActiveChatSessionId(null);
    activeChatMessages.value = [];
    activeChatProfile.value = null;
  }

  async function verifyAndEnterAdmin(passcode: string): Promise<{ ok: boolean; message: string }> {
    const res = await api.verifyAdminPasscode(passcode);
    if (res.authorized) {
      isAdmin.value = true;
      sessionStorage.setItem("automind_admin_mode", "1");
      return { ok: true, message: res.message || "已进入管理员模式" };
    }
    return { ok: false, message: res.message || "管理员密钥错误" };
  }

  function exitAdminMode() {
    isAdmin.value = false;
    pendingAdminRoute.value = null;
    sessionStorage.removeItem("automind_admin_mode");
  }

  function persistCompare() {
    localStorage.setItem("automind_compare_ids", JSON.stringify(compareIds.value));
  }

  async function refreshKbStatus() {
    try {
      kbStatus.value = await api.getKbStatus();
    } catch {
      // ignore initial offline state
    }
  }

  async function refreshModelConfig() {
    try {
      modelConfig.value = await api.getModelConfig();
    } catch {
      // ignore initial offline state
    }
  }

  async function refreshFavorites() {
    try {
      const res = await api.getFavorites();
      favoriteIds.value = res.ids || [];
      favorites.value = res.items || [];
    } catch {
      // ignore
    }
  }

  async function refreshHistory() {
    try {
      historyList.value = await api.getHistoryList();
    } catch {
      // ignore
    }
  }

  async function toggleFavorite(vehicleId: string) {
    const exists = favoriteIds.value.includes(vehicleId);
    try {
      if (exists) {
        await api.removeFavorite(vehicleId);
        favoriteIds.value = favoriteIds.value.filter((id) => id !== vehicleId);
        favorites.value = favorites.value.filter((v) => v.vehicle_id !== vehicleId);
        ElMessage.info("已取消收藏");
      } else {
        await api.addFavorite(vehicleId);
        favoriteIds.value = [vehicleId, ...favoriteIds.value];
        await refreshFavorites();
        ElMessage.success("已加入收藏");
      }
    } catch (e: any) {
      ElMessage.error(e.message || "操作失败");
    }
  }

  function toggleCompare(vehicleId: string) {
    if (compareIds.value.includes(vehicleId)) {
      compareIds.value = compareIds.value.filter((id) => id !== vehicleId);
      persistCompare();
      ElMessage.info("已从对比清单移除");
      return;
    }
    if (compareIds.value.length >= 5) {
      ElMessage.warning("最多同时对比 5 款车型");
      return;
    }
    compareIds.value = [...compareIds.value, vehicleId];
    persistCompare();
    ElMessage.success(`已加入对比（当前 ${compareIds.value.length}/5）`);
  }

  function setCompareIds(ids: string[]) {
    compareIds.value = ids.slice(0, 5);
    persistCompare();
  }

  return {
    kbStatus,
    modelConfig,
    modelSettingsOpen,
    theme,
    applyTheme,
    isAdmin,
    adminDialogOpen,
    pendingAdminRoute,
    compareIds,
    favoriteIds,
    favorites,
    historyList,
    pendingPrompt,
    activeChatSessionId,
    activeChatMessages,
    activeChatProfile,
    setActiveChatSessionId,
    clearActiveChat,
    verifyAndEnterAdmin,
    exitAdminMode,
    refreshKbStatus,
    refreshModelConfig,
    refreshFavorites,
    refreshHistory,
    toggleFavorite,
    toggleCompare,
    setCompareIds,
  };
});
