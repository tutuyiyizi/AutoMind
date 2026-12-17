<template>
  <el-drawer
    :model-value="modelValue"
    @update:model-value="$emit('update:modelValue', $event)"
    title="我的意向收藏夹"
    size="480px"
  >
    <div v-if="!store.favorites.length" class="fav-empty">
      <el-empty description="暂未收藏任何车型，可在车型库或对话推荐卡片中点击爱心收藏" />
      <el-button type="primary" @click="goVehicles">去车型库逛逛</el-button>
    </div>

    <div v-else class="fav-wrap">
      <div class="fav-toolbar">
        <div class="fav-count tabular-nums">已收藏 <strong>{{ store.favorites.length }}</strong> 款车型</div>
        <div class="fav-top-actions">
          <el-dropdown trigger="click" @command="handleExport">
            <el-button size="small" plain>
              <FileDown :size="13" style="margin-right: 4px" /> 导出清单
            </el-button>
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item command="print">打印 / 另存 PDF 报告</el-dropdown-item>
                <el-dropdown-item command="md">下载 Markdown 清单</el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
        </div>
      </div>

      <div class="fav-list">
        <div v-for="v in store.favorites" :key="v.vehicle_id" class="fav-item">
          <img :src="v.image_url" :alt="v.series" class="fav-img" @click="openDetail(v.vehicle_id)" />
          <div class="fav-info">
            <div class="fav-title" @click="openDetail(v.vehicle_id)">
              {{ v.brand }} {{ v.series }}
            </div>
            <div class="fav-trim">{{ v.trim?.startsWith(String(v.year)) ? v.trim : `${v.year}款 ${v.trim}` }}</div>
            <div class="fav-meta tabular-nums">
              <strong class="fav-price">{{ Number(v.msrp_wan).toFixed(2) }}万</strong>
              <span>{{ v.powertrain_type }}</span>
              <span>{{ v.wheelbase_mm }}mm</span>
              <span v-if="v.range_km">{{ v.range_km }}km</span>
            </div>
          </div>
          <div class="fav-item-ops">
            <el-button
              size="small"
              link
              :type="store.compareIds.includes(v.vehicle_id) ? 'primary' : 'default'"
              @click="store.toggleCompare(v.vehicle_id)"
            >
              {{ store.compareIds.includes(v.vehicle_id) ? "已在对比" : "+对比" }}
            </el-button>
            <el-button size="small" link type="danger" @click="store.toggleFavorite(v.vehicle_id)">
              <Trash2 :size="14" />
            </el-button>
          </div>
        </div>
      </div>

      <div class="fav-bottom-actions">
        <el-button
          type="primary"
          :disabled="store.favorites.length < 2"
          style="width: 100%"
          @click="sendAllToCompare"
        >
          <GitCompareArrows :size="15" style="margin-right: 6px" />
          一键对比收藏车型（最多前 5 款）
        </el-button>
        <el-button
          type="success"
          plain
          style="width: 100%; margin-left: 0"
          @click="askAiFinalPick"
        >
          <Sparkles :size="15" style="margin-right: 6px" />
          让 AI 智能体帮我对收藏车型做终极 PK 推荐
        </el-button>
      </div>
    </div>
  </el-drawer>
</template>

<script setup lang="ts">
import { useRouter } from "vue-router";
import { ElMessage } from "element-plus";
import { FileDown, GitCompareArrows, Sparkles, Trash2 } from "lucide-vue-next";
import { useAppStore } from "@/stores/appStore";
import { exportFavoritesDecisionReport } from "@/utils/reportExporter";

defineProps<{ modelValue: boolean }>();
const emit = defineEmits<{ (e: "update:modelValue", v: boolean): void }>();

const router = useRouter();
const store = useAppStore();

function close() {
  emit("update:modelValue", false);
}

function goVehicles() {
  close();
  router.push("/vehicles");
}

function openDetail(vid: string) {
  close();
  router.push({ path: "/vehicles", query: { detail: vid } });
}

function sendAllToCompare() {
  const ids = store.favorites.slice(0, 5).map((v) => v.vehicle_id);
  store.setCompareIds(ids);
  close();
  router.push("/compare");
}

function askAiFinalPick() {
  const cars = store.favorites.slice(0, 5);
  const names = cars.map((v) => `${v.brand}${v.series}(${v.year}款 ${v.trim}，${v.msrp_wan}万)`).join("、");
  const prompt = `我收藏了以下意向车型：${names}。请帮我查询并核实它们的真实配置差异、优缺点和五年用车成本，给我一个清晰的最终选购排序和推荐理由。`;
  store.pendingPrompt = prompt;
  close();
  router.push({ path: "/chat", query: { new: String(Date.now()) } });
}

function handleExport(cmd: "print" | "md") {
  try {
    exportFavoritesDecisionReport({ vehicles: store.favorites, format: cmd });
    if (cmd === "md") ElMessage.success("收藏车型 Markdown 报告已下载");
  } catch (e: any) {
    ElMessage.warning(e.message || "导出失败");
  }
}
</script>

<style scoped>
.fav-empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  padding-top: 40px;
}
.fav-wrap {
  display: flex;
  flex-direction: column;
  height: 100%;
  gap: 14px;
}
.fav-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding-bottom: 10px;
  border-bottom: 1px solid var(--am-border);
}
.fav-count {
  font-size: 13px;
  color: var(--am-ink-secondary);
}
.fav-list {
  flex: 1;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.fav-item {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px;
  border: 1px solid var(--am-border);
  border-radius: 10px;
  background: var(--am-surface-soft);
}
.fav-img {
  width: 82px;
  height: 52px;
  border-radius: 7px;
  object-fit: cover;
  cursor: pointer;
  flex-shrink: 0;
  background: var(--am-surface-muted);
}
.fav-info {
  flex: 1;
  min-width: 0;
}
.fav-title {
  font-size: 14px;
  font-weight: 700;
  color: var(--am-ink);
  cursor: pointer;
}
.fav-title:hover {
  color: var(--am-primary);
}
.fav-trim {
  font-size: 11.5px;
  color: var(--am-ink-muted);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.fav-meta {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 4px;
  font-size: 11.5px;
  color: var(--am-ink-secondary);
}
.fav-price {
  color: var(--am-primary);
  font-size: 13px;
}
.fav-item-ops {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 4px;
}
.fav-bottom-actions {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding-top: 12px;
  border-top: 1px solid var(--am-border);
}
</style>
