<template>
  <div class="am-page">
    <div class="am-page-header">
      <div>
        <h1 class="am-page-title">多车型对比中心</h1>
        <p class="am-page-subtitle">支持 2 至 5 款真实车型 16 项参数横向对比、差异高亮、优势标识、多维图表与 AI 综合点评</p>
      </div>
      <div class="cmp-controls">
        <el-checkbox v-model="diffOnly" @change="onDiffToggle">
          仅看差异项
          <span v-if="compareData" class="diff-count-tag tabular-nums">
            ({{ diffStats.diff }}/{{ diffStats.total }} 项有差异)
          </span>
        </el-checkbox>
        <el-dropdown trigger="click" :disabled="!compareData" @command="handleExportCompare">
          <el-button plain :disabled="!compareData">
            <FileDown :size="14" style="margin-right: 5px" /> 导出对比报告
          </el-button>
          <template #dropdown>
            <el-dropdown-menu>
              <el-dropdown-item command="print">打印 / 另存 PDF 决策报告</el-dropdown-item>
              <el-dropdown-item command="md">下载 Markdown 对比报告</el-dropdown-item>
            </el-dropdown-menu>
          </template>
        </el-dropdown>
        <el-button type="primary" :loading="aiLoading" :disabled="!compareData" @click="runAiAnalysis">
          <Sparkles :size="14" style="margin-right: 5px" /> {{ aiLoading ? "AI 分析生成中..." : "AI 综合对比分析" }}
        </el-button>
      </div>
    </div>

    <!-- 车型选择器 -->
    <section class="am-card selector-bar">
      <div class="sel-left">
        <span class="sel-label">选择对比车型（2–5款）：</span>
        <el-select
          v-model="selectedIds"
          multiple
          filterable
          :multiple-limit="5"
          placeholder="搜索并选择 2-5 款车型"
          style="min-width: 440px; flex: 1"
          @change="onSelectChange"
        >
          <el-option
            v-for="v in allVehicles"
            :key="v.vehicle_id"
            :label="`${v.brand} ${v.series} ${v.year}款 ${v.trim} (${v.msrp_wan}万)`"
            :value="v.vehicle_id"
          />
        </el-select>
      </div>
      <div class="sel-right">
        <span class="sel-label">对比成本假设：</span>
        <el-input-number v-model="dailyKm" :min="10" :max="300" :step="10" size="small" style="width: 110px" />
        <span class="sel-unit">km/天</span>
        <el-button type="primary" size="small" @click="loadCompare">刷新对比</el-button>
      </div>
    </section>

    <div v-if="selectedIds.length < 2" class="am-card empty-box">
      <el-empty description="请至少选择 2 款车型开始对比（最多支持 5 款）" />
    </div>

    <div v-else v-loading="loading">
      <!-- AI 综合分析结果（点击按钮立即展开并流式输出，与下方真实参数图表区分） -->
      <section v-if="aiLoading || aiAnalysis" ref="aiBoxRef" class="am-card ai-box">
        <div class="ai-head">
          <Sparkles :size="16" />
          <span>
            {{
              aiLoading
                ? `AutoMind AI 正在基于 ${compareData?.vehicles?.length || selectedIds.length} 款车型真实参数生成综合对比点评...`
                : "AutoMind AI 综合对比结论（大模型严格基于下表真实数据生成）"
            }}
          </span>
        </div>
        <div v-if="aiLoading && !aiAnalysis" class="ai-streaming-hint">
          正在读取各车型指导价、续航、配置与五年成本对比表，马上逐字输出分析结论…
        </div>
        <MarkdownRenderer v-if="aiAnalysis" :content="aiAnalysis" />
      </section>

      <!-- 核心参数对比表 -->
      <section v-if="compareData" class="am-card table-card">
        <div class="cmp-table-wrap">
          <table class="cmp-table">
            <thead>
              <tr>
                <th class="dim-col">对比维度</th>
                <th v-for="v in compareData.vehicles" :key="v.vehicle_id" class="car-col">
                  <img :src="v.image_url" class="cmp-img" />
                  <div class="cmp-name">{{ v.brand }} {{ v.series }}</div>
                  <div class="cmp-trim">{{ v.year }}款 {{ v.trim }}</div>
                  <div class="cmp-price tabular-nums">{{ v.msrp_wan.toFixed(2) }} 万元</div>
                </th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="dim in visibleDimensions"
                :key="dim.key"
                :class="{ 'diff-row': dim.has_diff }"
              >
                <td class="dim-col">
                  <span>{{ dim.label }}</span>
                  <span v-if="dim.has_diff" class="diff-dot" title="存在差异"></span>
                </td>
                <td
                  v-for="(val, idx) in dim.values"
                  :key="idx"
                  class="val-col tabular-nums"
                  :class="{ best: dim.best_indices.includes(idx) }"
                >
                  <span>{{ val }}</span>
                  <span v-if="dim.best_indices.includes(idx)" class="best-badge">优势</span>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <!-- 4 组 ECharts 真实数据图表 -->
      <section v-if="compareData" class="charts-grid">
        <div class="am-card chart-card">
          <div class="chart-title">六维综合能力雷达图</div>
          <EChartBox :option="radarOption" height="320px" />
        </div>
        <div class="am-card chart-card">
          <div class="chart-title">官方指导价对比（万元）</div>
          <EChartBox :option="priceOption" height="320px" />
        </div>
        <div class="am-card chart-card">
          <div class="chart-title-row">
            <div class="chart-title">{{ rangeChartTitle }}</div>
            <span v-if="rangeChartHint" class="chart-hint">{{ rangeChartHint }}</span>
          </div>
          <EChartBox :option="rangeOption" height="320px" />
        </div>
        <div class="am-card chart-card">
          <div class="chart-title">五年用车使用费用构成对比（元）</div>
          <EChartBox :option="costOption" height="320px" />
        </div>
      </section>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onMounted, ref } from "vue";
import { ElMessage } from "element-plus";
import { FileDown, Sparkles } from "lucide-vue-next";
import { api } from "@/api/client";
import { useAppStore } from "@/stores/appStore";
import EChartBox from "@/components/EChartBox.vue";
import MarkdownRenderer from "@/components/MarkdownRenderer.vue";
import { exportCompareDecisionReport } from "@/utils/reportExporter";

const store = useAppStore();
const allVehicles = ref<any[]>([]);
const selectedIds = ref<string[]>([...store.compareIds]);
const dailyKm = ref(60);
const diffOnly = ref(false);
const loading = ref(false);
const compareData = ref<any>(null);
const aiLoading = ref(false);
const aiAnalysis = ref("");
const aiBoxRef = ref<HTMLElement | null>(null);

const PALETTE = ["#1d4ed8", "#059669", "#d97706", "#7c3aed", "#dc2626"];

const diffStats = computed(() => {
  const dims = compareData.value?.dimensions || [];
  const diff = dims.filter((d: any) => d.has_diff).length;
  return { total: dims.length, diff, same: dims.length - diff };
});

const visibleDimensions = computed(() => {
  if (!compareData.value) return [];
  const dims = compareData.value.dimensions || [];
  return diffOnly.value ? dims.filter((d: any) => d.has_diff) : dims;
});

function onDiffToggle(val: any) {
  if (!compareData.value) return;
  if (val) {
    if (diffStats.value.same === 0) {
      ElMessage.info(`当前对比的车型在全部 ${diffStats.value.total} 项参数上均存在差异`);
    } else {
      ElMessage.success(`已隐藏 ${diffStats.value.same} 项完全相同的参数，仅展示 ${diffStats.value.diff} 项差异维度`);
    }
  } else {
    ElMessage.info(`已恢复显示全部 ${diffStats.value.total} 项对比维度`);
  }
}

function onSelectChange(ids: string[]) {
  store.setCompareIds(ids);
  if (ids.length >= 2) loadCompare();
  else compareData.value = null;
}

async function loadCompare() {
  if (selectedIds.value.length < 2) return;
  loading.value = true;
  aiAnalysis.value = "";
  try {
    compareData.value = await api.compareVehicles({
      vehicle_ids: selectedIds.value,
      daily_km: dailyKm.value,
      driving_days_per_year: 300,
    });
  } catch (e: any) {
    ElMessage.error(e.message || "对比加载失败");
  } finally {
    loading.value = false;
  }
}

async function runAiAnalysis() {
  if (selectedIds.value.length < 2 || aiLoading.value) return;
  aiLoading.value = true;
  aiAnalysis.value = "";
  await nextTick();
  aiBoxRef.value?.scrollIntoView({ behavior: "smooth", block: "nearest" });
  try {
    await api.streamCompareAiAnalyze(
      {
        vehicle_ids: selectedIds.value,
        daily_km: dailyKm.value,
        driving_days_per_year: 300,
      },
      (ev) => {
        if (ev.type === "token" && ev.content) {
          aiAnalysis.value += ev.content;
        } else if (ev.type === "done" && ev.analysis) {
          aiAnalysis.value = ev.analysis;
        } else if (ev.type === "error") {
          throw new Error(ev.message || "AI 对比分析失败");
        }
      }
    );
  } catch (e: any) {
    ElMessage.error(e.message || "AI 分析失败");
  } finally {
    aiLoading.value = false;
  }
}

function handleExportCompare(cmd: "print" | "md") {
  if (!compareData.value) return;
  try {
    exportCompareDecisionReport({
      compareData: compareData.value,
      aiAnalysis: aiAnalysis.value,
      dailyKm: dailyKm.value,
      format: cmd,
    });
    if (cmd === "md") ElMessage.success("车型对比 Markdown 报告已下载");
  } catch (e: any) {
    ElMessage.warning(e.message || "导出失败");
  }
}

const radarOption = computed(() => {
  const r = compareData.value?.charts?.radar;
  if (!r) return {};
  const ink = "#f1f5f9";
  const gridLine = "rgba(148, 163, 184, 0.25)";
  return {
    color: PALETTE,
    tooltip: { trigger: "item" },
    legend: {
      bottom: 0,
      textStyle: { color: ink, fontSize: 12, fontWeight: 500 },
    },
    radar: {
      center: ["50%", "44%"],
      radius: "54%",
      axisName: {
        color: ink,
        fontSize: 12.5,
        fontWeight: 600,
      },
      splitLine: { lineStyle: { color: gridLine } },
      axisLine: { lineStyle: { color: gridLine } },
      indicator: r.indicators.map((name: string) => ({ name, max: 100 })),
    },
    series: [
      {
        type: "radar",
        data: r.series.map((s: any) => ({
          value: s.values,
          name: s.name.slice(0, 20),
          areaStyle: { opacity: 0.14 },
        })),
      },
    ],
  };
});

const priceOption = computed(() => {
  const rows = compareData.value?.charts?.price_bar || [];
  return {
    tooltip: { trigger: "axis" },
    grid: { left: 48, right: 20, top: 28, bottom: 64 },
    xAxis: {
      type: "category",
      data: rows.map((x: any) => x.name),
      axisLabel: { fontSize: 11, lineHeight: 16, interval: 0 },
    },
    yAxis: { type: "value", name: "万元" },
    series: [
      {
        type: "bar",
        barMaxWidth: 44,
        data: rows.map((x: any, i: number) => ({
          value: x.value,
          itemStyle: { color: PALETTE[i % PALETTE.length], borderRadius: [6, 6, 0, 0] },
        })),
        label: { show: true, position: "top", formatter: "{c}万" },
      },
    ],
  };
});

const rangeChartTitle = computed(() => {
  const rows = compareData.value?.charts?.range_bar || [];
  const hasEv = rows.some((x: any) => (x.ev_range || 0) > 0);
  const hasFuelOnly = rows.some((x: any) => !x.ev_range && (x.fuel_consumption || 0) > 0);
  if (hasEv && hasFuelOnly) return "续航里程与官方油耗对比（km / L·100km⁻¹）";
  if (!hasEv && hasFuelOnly) return "官方综合油耗对比（L/100km）";
  return "纯电续航与综合续航对比（km）";
});

const rangeChartHint = computed(() => {
  const rows = compareData.value?.charts?.range_bar || [];
  const hasEv = rows.some((x: any) => (x.ev_range || 0) > 0);
  const hasFuelOnly = rows.some((x: any) => !x.ev_range && (x.fuel_consumption || 0) > 0);
  if (hasEv && hasFuelOnly) return "新能源展示续航(左轴 km) · 燃油车展示官方油耗(右轴 L/100km)";
  return "";
});

const rangeOption = computed(() => {
  const rows = compareData.value?.charts?.range_bar || [];
  const hasEv = rows.some((x: any) => (x.ev_range || 0) > 0);
  const hasDistinctComp = rows.some(
    (x: any) => (x.comprehensive_range || 0) > 0 && x.comprehensive_range !== x.ev_range
  );
  const hasFuelOnly = rows.some((x: any) => !x.ev_range && (x.fuel_consumption || 0) > 0);
  const hasAnyFuel = rows.some((x: any) => (x.fuel_consumption || 0) > 0);
  const showFuelBar = hasFuelOnly || (!hasEv && hasAnyFuel);

  const yAxes: any[] = [];
  const series: any[] = [];

  if (hasEv) {
    yAxes.push({ type: "value", name: "续航 (km)", nameGap: 12, min: 0 });
    series.push({
      name: "标称纯电续航 (km)",
      type: "bar",
      yAxisIndex: 0,
      barMaxWidth: 32,
      itemStyle: { color: "#1d4ed8", borderRadius: [5, 5, 0, 0] },
      label: {
        show: true,
        position: "top",
        fontSize: 11,
        formatter: (p: any) => (p.value ? `${p.value}km` : ""),
      },
      data: rows.map((x: any) => (x.ev_range ? x.ev_range : null)),
    });
    if (hasDistinctComp) {
      series.push({
        name: "综合续航 (km)",
        type: "bar",
        yAxisIndex: 0,
        barMaxWidth: 32,
        itemStyle: { color: "#10b981", borderRadius: [5, 5, 0, 0] },
        label: {
          show: true,
          position: "top",
          fontSize: 11,
          formatter: (p: any) => (p.value ? `${p.value}km` : ""),
        },
        data: rows.map((x: any) => (x.comprehensive_range ? x.comprehensive_range : null)),
      });
    }
  }

  if (showFuelBar) {
    const fuelAxisIdx = yAxes.length;
    yAxes.push({
      type: "value",
      name: "油耗 (L/100km)",
      nameGap: 12,
      min: 0,
      splitLine: { show: !hasEv },
    });
    series.push({
      name: "官方综合油耗 (L/100km)",
      type: "bar",
      yAxisIndex: fuelAxisIdx,
      barMaxWidth: 32,
      itemStyle: { color: "#d97706", borderRadius: [5, 5, 0, 0] },
      label: {
        show: true,
        position: "top",
        fontSize: 11,
        formatter: (p: any) => (p.value ? `${p.value}L` : ""),
      },
      data: rows.map((x: any) => (x.fuel_consumption ? x.fuel_consumption : null)),
    });
  }

  return {
    tooltip: {
      trigger: "axis",
      axisPointer: { type: "shadow" },
      formatter: (params: any[]) => {
        if (!params?.length) return "";
        const idx = params[0].dataIndex;
        const row = rows[idx];
        if (!row) return "";
        const title = String(row.name || "").replace("\n", " · ");
        const lines = [`<strong>${title}</strong>`, `动力类型：${row.powertrain_type || "—"}`];
        if (row.ev_range) {
          lines.push(`标称纯电续航：${row.ev_range} km${row.range_standard ? ` (${row.range_standard})` : ""}`);
        } else {
          lines.push(`纯电续航：无（${row.powertrain_type || "燃油"}车型不适用）`);
        }
        if (row.comprehensive_range && row.comprehensive_range !== row.ev_range) {
          lines.push(`综合续航：${row.comprehensive_range} km`);
        }
        if (row.fuel_consumption) {
          lines.push(`官方油耗：${row.fuel_consumption} L/100km (${row.fuel_standard || "WLTC"})`);
        }
        if (row.electric_consumption) {
          lines.push(`官方电耗：${row.electric_consumption} kWh/100km`);
        }
        return lines.join("<br/>");
      },
    },
    legend: { top: 2, textStyle: { fontSize: 11.5 } },
    grid: { left: 56, right: showFuelBar && hasEv ? 64 : 22, top: 62, bottom: 64 },
    xAxis: {
      type: "category",
      data: rows.map((x: any) => x.name),
      axisLabel: { fontSize: 11, lineHeight: 16, interval: 0 },
    },
    yAxis: yAxes.length ? yAxes : [{ type: "value", name: "km" }],
    series,
  };
});

const costOption = computed(() => {
  const rows = compareData.value?.charts?.cost_5y_bar || [];
  return {
    tooltip: { trigger: "axis", axisPointer: { type: "shadow" } },
    legend: { top: 0 },
    grid: { left: 74, right: 20, top: 48, bottom: 64 },
    xAxis: {
      type: "category",
      data: rows.map((x: any) => x.name),
      axisLabel: { fontSize: 11, lineHeight: 16, interval: 0 },
    },
    yAxis: { type: "value", name: "元" },
    series: [
      { name: "5年能耗费", type: "bar", stack: "cost", barMaxWidth: 42, itemStyle: { color: "#1d4ed8" }, data: rows.map((x: any) => x.energy_5y) },
      { name: "5年保险费", type: "bar", stack: "cost", itemStyle: { color: "#059669" }, data: rows.map((x: any) => x.insurance_5y) },
      { name: "5年保养费", type: "bar", stack: "cost", itemStyle: { color: "#d97706" }, data: rows.map((x: any) => x.maintenance_5y) },
      { name: "5年停车费", type: "bar", stack: "cost", itemStyle: { color: "#94a3b8" }, data: rows.map((x: any) => x.parking_5y) },
    ],
  };
});

onMounted(async () => {
  const res = await api.getVehicles({ page: 1, page_size: 200 });
  allVehicles.value = res.items || [];
  if (selectedIds.value.length >= 2) {
    loadCompare();
  }
});
</script>

<style scoped>
.cmp-controls {
  display: flex;
  align-items: center;
  gap: 14px;
}
.diff-count-tag {
  font-size: 11.5px;
  color: var(--am-ink-muted);
  margin-left: 2px;
}
.ai-streaming-hint {
  font-size: 13px;
  color: var(--am-ink-secondary);
  padding: 6px 0;
}
.selector-bar {
  padding: 14px 18px;
  margin-bottom: 18px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  flex-wrap: wrap;
}
.sel-left,
.sel-right {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}
.sel-label {
  font-size: 13px;
  font-weight: 600;
  color: var(--am-ink-secondary);
}
.sel-unit {
  font-size: 12.5px;
  color: var(--am-ink-muted);
}
.empty-box {
  padding: 40px;
}
.ai-box {
  padding: 18px 22px;
  margin-bottom: 18px;
  border-color: rgba(59, 130, 246, 0.35);
  background: var(--am-primary-soft);
}
.ai-head {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 15px;
  font-weight: 700;
  color: var(--am-primary);
  margin-bottom: 10px;
}
.table-card {
  overflow: hidden;
  margin-bottom: 20px;
}
.cmp-table-wrap {
  overflow-x: auto;
}
.cmp-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 13px;
}
.cmp-table th,
.cmp-table td {
  border-bottom: 1px solid var(--am-border);
  border-right: 1px solid var(--am-border);
  padding: 11px 14px;
  vertical-align: top;
}
.cmp-table th:last-child,
.cmp-table td:last-child {
  border-right: none;
}
.dim-col {
  width: 190px;
  min-width: 170px;
  background: var(--am-surface-soft);
  font-weight: 600;
  color: var(--am-ink-secondary);
}
.car-col {
  min-width: 210px;
  text-align: left;
  background: var(--am-surface-solid);
}
.cmp-img {
  width: 100%;
  aspect-ratio: 16/9;
  object-fit: cover;
  border-radius: 8px;
  margin-bottom: 8px;
  background: var(--am-surface-muted);
}
.cmp-name {
  font-size: 15px;
  font-weight: 700;
  color: var(--am-ink);
}
.cmp-trim {
  font-size: 12px;
  color: var(--am-ink-muted);
  margin-top: 2px;
}
.cmp-price {
  font-size: 17px;
  font-weight: 750;
  color: var(--am-primary);
  margin-top: 4px;
}
.diff-row td.val-col {
  background: var(--am-surface-soft);
}
.diff-dot {
  display: inline-block;
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--am-primary);
  margin-left: 6px;
  vertical-align: middle;
}
.val-col.best {
  background: var(--am-success-soft) !important;
  color: var(--am-success);
  font-weight: 650;
}
.best-badge {
  display: inline-block;
  margin-left: 6px;
  font-size: 10.5px;
  background: #059669;
  color: #fff;
  padding: 1px 6px;
  border-radius: 4px;
}
.charts-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px;
}
.chart-card {
  padding: 16px 18px;
}
.chart-title-row {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 8px;
  flex-wrap: wrap;
  margin-bottom: 8px;
}
.chart-title-row .chart-title {
  margin-bottom: 0;
}
.chart-hint {
  font-size: 11.5px;
  color: var(--am-ink-muted);
}
.chart-title {
  font-size: 14.5px;
  font-weight: 700;
  margin-bottom: 8px;
}
@media (max-width: 1000px) {
  .charts-grid { grid-template-columns: 1fr; }
}
</style>
