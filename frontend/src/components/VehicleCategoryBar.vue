<template>
  <section class="cat-bar am-card" aria-label="按车型分类快速选车">
    <div class="cat-row">
      <div
        v-for="cat in categories"
        :key="cat.key"
        class="cat-item-wrap"
        @mouseenter="openKey = cat.children ? cat.key : null"
        @mouseleave="openKey = null"
      >
        <button
          type="button"
          class="cat-btn"
          :class="{ active: isActive(cat) }"
          @click="selectCategory(cat)"
        >
          <span class="cat-svg" aria-hidden="true">
            <!-- 全部车型 -->
            <svg v-if="cat.key === 'all'" viewBox="0 0 64 28" fill="none">
              <path d="M11 20H7.5a2 2 0 0 1-2-2v-3.2c0-.9.5-1.7 1.3-2.1l5.2-2.2 5.4-4.5A4 4 0 0 1 20 5h19.5a4 4 0 0 1 2.9 1.3l5.1 5.4 6.8 1.5c1.3.3 2.2 1.4 2.2 2.8V18a2 2 0 0 1-2 2h-3.2" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>
              <path d="M21 20h20" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/>
              <circle cx="16" cy="20" r="4.2" stroke="currentColor" stroke-width="1.8"/>
              <circle cx="46" cy="20" r="4.2" stroke="currentColor" stroke-width="1.8"/>
              <path d="M19 11.5h23.5" stroke="currentColor" stroke-width="1.4" stroke-linecap="round"/>
              <path d="M30 5.5v6" stroke="currentColor" stroke-width="1.4" stroke-linecap="round"/>
            </svg>

            <!-- 新能源（流线车身+闪电标识） -->
            <svg v-else-if="cat.key === 'nev'" viewBox="0 0 64 28" fill="none">
              <path d="M11 20H7.2a2 2 0 0 1-2-2v-2.6c0-1 .6-1.9 1.5-2.3l6.2-2.4 6.5-4.3A5 5 0 0 1 22.2 5.5h16.6a5 5 0 0 1 3.4 1.3l6.1 5.1 6.2 1.3c1.3.3 2.3 1.4 2.3 2.8V18a2 2 0 0 1-2 2h-3.3" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>
              <path d="M20.5 20h21" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/>
              <circle cx="15.8" cy="20" r="4.2" stroke="currentColor" stroke-width="1.8"/>
              <circle cx="46.2" cy="20" r="4.2" stroke="currentColor" stroke-width="1.8"/>
              <path d="M32.5 8.5L28.5 14h3.2l-1.2 4 4.5-5.7h-3.3l.8-3.8Z" fill="currentColor"/>
            </svg>

            <!-- 轿车（经典三厢轮廓） -->
            <svg v-else-if="cat.key === 'sedan'" viewBox="0 0 64 28" fill="none">
              <path d="M10.8 20H7a1.8 1.8 0 0 1-1.8-1.8v-2.5c0-1 .6-1.8 1.5-2.2l6.8-2.1 5.8-4.8A4.2 4.2 0 0 1 22 5.6h15.2a4.2 4.2 0 0 1 3.1 1.4l4.7 4.7 8.8 1.4c1.3.2 2.2 1.3 2.2 2.6v2.5A1.8 1.8 0 0 1 54.2 20H51" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>
              <path d="M20.2 20h21.6" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/>
              <circle cx="15.5" cy="20" r="4.1" stroke="currentColor" stroke-width="1.8"/>
              <circle cx="46.2" cy="20" r="4.1" stroke="currentColor" stroke-width="1.8"/>
              <path d="M18.2 11.4h25.4M29.5 5.8v5.6" stroke="currentColor" stroke-width="1.4" stroke-linecap="round"/>
            </svg>

            <!-- SUV（高车身+车顶行李架+轮眉轮廓） -->
            <svg v-else-if="cat.key === 'suv'" viewBox="0 0 64 28" fill="none">
              <path d="M10.8 20H7.2a1.8 1.8 0 0 1-1.8-1.8v-3.5c0-1 .7-1.9 1.7-2.2l5.6-1.5 4.2-5.4A3.5 3.5 0 0 1 19.7 4.2h23.8a3.2 3.2 0 0 1 2.7 1.5l3.6 5.5 5.4 1.3c1.2.3 2.1 1.4 2.1 2.6v3.1A1.8 1.8 0 0 1 55.5 20h-3.8" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>
              <path d="M20.6 20h21.8" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/>
              <circle cx="15.6" cy="20" r="4.4" stroke="currentColor" stroke-width="1.8"/>
              <circle cx="47" cy="20" r="4.4" stroke="currentColor" stroke-width="1.8"/>
              <path d="M21 2.4h20.5" stroke="currentColor" stroke-width="1.4" stroke-linecap="round"/>
              <path d="M16.8 11h31.2M29 4.4V11M40.5 4.4V11" stroke="currentColor" stroke-width="1.4" stroke-linecap="round"/>
            </svg>

            <!-- MPV（长轴平直车顶+侧滑门比例） -->
            <svg v-else-if="cat.key === 'mpv'" viewBox="0 0 64 28" fill="none">
              <path d="M10.8 20H7a1.8 1.8 0 0 1-1.8-1.8v-4.2c0-1 .5-1.9 1.3-2.5l6.2-5.4A4.5 4.5 0 0 1 15.7 5h34.8a3.5 3.5 0 0 1 3.4 2.6l2.4 7.7c.2.6.3 1.2.3 1.8v1.1A1.8 1.8 0 0 1 54.8 20h-3.5" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>
              <path d="M20.2 20h22" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/>
              <circle cx="15.5" cy="20" r="4.1" stroke="currentColor" stroke-width="1.8"/>
              <circle cx="46.8" cy="20" r="4.1" stroke="currentColor" stroke-width="1.8"/>
              <path d="M13 11.4h39.5M24.5 5.2v6.2M38.5 5.2v6.2M31.5 14.5h5" stroke="currentColor" stroke-width="1.4" stroke-linecap="round"/>
            </svg>

            <!-- 旅行车 / 猎装（长后悬溜背瓦罐） -->
            <svg v-else-if="cat.key === 'wagon'" viewBox="0 0 64 28" fill="none">
              <path d="M10.8 20H7a1.8 1.8 0 0 1-1.8-1.8v-2.8c0-1 .6-1.8 1.5-2.2l6.5-2 5.4-4.7A4.2 4.2 0 0 1 21.4 5.5h23.8a3.8 3.8 0 0 1 3.1 1.6l4.6 5.2 2.2 1.2c1 .5 1.7 1.6 1.7 2.8v1.9A1.8 1.8 0 0 1 55 20h-3.6" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>
              <path d="M20.2 20h22" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/>
              <circle cx="15.5" cy="20" r="4.1" stroke="currentColor" stroke-width="1.8"/>
              <circle cx="46.8" cy="20" r="4.1" stroke="currentColor" stroke-width="1.8"/>
              <path d="M17.5 11.4h33.2M28.5 5.7v5.7M40.5 5.7v5.7" stroke="currentColor" stroke-width="1.4" stroke-linecap="round"/>
            </svg>

            <!-- 燃油 / 双擎（传统动力+油滴标志） -->
            <svg v-else viewBox="0 0 64 28" fill="none">
              <path d="M10.8 20H7a1.8 1.8 0 0 1-1.8-1.8v-2.6c0-1 .6-1.8 1.5-2.2l6.5-2.1 5.6-4.7A4.2 4.2 0 0 1 21.5 5.6h16a4.2 4.2 0 0 1 3.1 1.4l4.8 4.7 8.4 1.4c1.3.2 2.2 1.3 2.2 2.6v2.5A1.8 1.8 0 0 1 54.2 20H51" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>
              <path d="M20.2 20h21.6" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/>
              <circle cx="15.5" cy="20" r="4.1" stroke="currentColor" stroke-width="1.8"/>
              <circle cx="46.2" cy="20" r="4.1" stroke="currentColor" stroke-width="1.8"/>
              <path d="M31.5 9.2s3 3.4 3 5.2a3 3 0 1 1-6 0c0-1.8 3-5.2 3-5.2Z" stroke="currentColor" stroke-width="1.5" stroke-linejoin="round"/>
            </svg>
          </span>

          <span class="cat-label">
            {{ cat.label }}
            <ChevronDown v-if="cat.children" :size="12" class="cat-caret" />
          </span>
        </button>

        <!-- 悬停展开二级细分级别/动力弹窗（与汽车之家风格一致） -->
        <div v-if="cat.children && openKey === cat.key" class="cat-dropdown">
          <button
            v-for="sub in cat.children"
            :key="sub.label"
            type="button"
            class="cat-sub-btn"
            :class="{ active: isSubActive(sub) }"
            @click="selectSub(sub)"
          >
            {{ sub.label }}
          </button>
        </div>
      </div>
    </div>
  </section>
</template>

<script setup lang="ts">
import { ref } from "vue";
import { ChevronDown } from "lucide-vue-next";

export interface CategorySelection {
  body_type?: string;
  segment?: string;
  powertrain_type?: string;
}

interface SubOption {
  label: string;
  filter: CategorySelection;
}

interface CategoryDef {
  key: string;
  label: string;
  filter: CategorySelection;
  children?: SubOption[];
}

const props = withDefaults(
  defineProps<{
    bodyType?: string;
    segment?: string;
    powertrainType?: string;
  }>(),
  {
    bodyType: "",
    segment: "",
    powertrainType: "",
  }
);

const emit = defineEmits<{
  (e: "select", payload: CategorySelection): void;
}>();

const openKey = ref<string | null>(null);

const categories: CategoryDef[] = [
  {
    key: "all",
    label: "全部车型",
    filter: { body_type: "", segment: "", powertrain_type: "" },
  },
  {
    key: "nev",
    label: "新能源",
    filter: { body_type: "", segment: "", powertrain_type: "新能源" },
    children: [
      { label: "全部新能源 (59)", filter: { body_type: "", segment: "", powertrain_type: "新能源" } },
      { label: "纯电 BEV (35)", filter: { body_type: "", segment: "", powertrain_type: "纯电" } },
      { label: "插电混动 PHEV (17)", filter: { body_type: "", segment: "", powertrain_type: "插电混动" } },
      { label: "增程 EREV (7)", filter: { body_type: "", segment: "", powertrain_type: "增程" } },
    ],
  },
  {
    key: "sedan",
    label: "轿车",
    filter: { body_type: "轿车", segment: "", powertrain_type: "" },
    children: [
      { label: "全部轿车 (43)", filter: { body_type: "轿车", segment: "", powertrain_type: "" } },
      { label: "小型车 (2)", filter: { body_type: "轿车", segment: "小型车", powertrain_type: "" } },
      { label: "紧凑型车 (11)", filter: { body_type: "轿车", segment: "紧凑型车", powertrain_type: "" } },
      { label: "中型车 (17)", filter: { body_type: "轿车", segment: "中型车", powertrain_type: "" } },
      { label: "中大型车 (13)", filter: { body_type: "轿车", segment: "中大型车", powertrain_type: "" } },
    ],
  },
  {
    key: "suv",
    label: "SUV",
    filter: { body_type: "SUV", segment: "", powertrain_type: "" },
    children: [
      { label: "全部 SUV (51)", filter: { body_type: "SUV", segment: "", powertrain_type: "" } },
      { label: "紧凑型 SUV (20)", filter: { body_type: "SUV", segment: "紧凑型SUV", powertrain_type: "" } },
      { label: "中型 SUV (22)", filter: { body_type: "SUV", segment: "中型SUV", powertrain_type: "" } },
      { label: "中大型 SUV (7)", filter: { body_type: "SUV", segment: "中大型SUV", powertrain_type: "" } },
      { label: "大型 SUV (2)", filter: { body_type: "SUV", segment: "大型SUV", powertrain_type: "" } },
    ],
  },
  {
    key: "mpv",
    label: "MPV",
    filter: { body_type: "MPV", segment: "", powertrain_type: "" },
  },
  {
    key: "wagon",
    label: "旅行车",
    filter: { body_type: "旅行车", segment: "", powertrain_type: "" },
  },
  {
    key: "ice",
    label: "燃油/双擎",
    filter: { body_type: "", segment: "", powertrain_type: "燃油" },
    children: [
      { label: "燃油车 (33)", filter: { body_type: "", segment: "", powertrain_type: "燃油" } },
      { label: "油电混动 HEV (8)", filter: { body_type: "", segment: "", powertrain_type: "油电混动" } },
    ],
  },
];

function isActive(cat: CategoryDef): boolean {
  const b = props.bodyType || "";
  const p = props.powertrainType || "";
  if (cat.key === "all") return !b && !p;
  if (cat.key === "nev") return !b && ["新能源", "纯电", "插电混动", "增程"].includes(p);
  if (cat.key === "ice") return !b && ["燃油", "油电混动"].includes(p);
  return b === cat.filter.body_type;
}

function isSubActive(sub: SubOption): boolean {
  return (
    (props.bodyType || "") === (sub.filter.body_type || "") &&
    (props.segment || "") === (sub.filter.segment || "") &&
    (props.powertrainType || "") === (sub.filter.powertrain_type || "")
  );
}

function selectCategory(cat: CategoryDef) {
  openKey.value = null;
  emit("select", { ...cat.filter });
}

function selectSub(sub: SubOption) {
  openKey.value = null;
  emit("select", { ...sub.filter });
}
</script>

<style scoped>
.cat-bar {
  padding: 10px 16px;
  margin-bottom: 16px;
  overflow: visible;
}
.cat-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  flex-wrap: wrap;
}
.cat-item-wrap {
  position: relative;
  flex: 1 1 112px;
}
.cat-btn {
  width: 100%;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  padding: 9px 10px;
  border-radius: 10px;
  border: 1px solid transparent;
  background: transparent;
  color: var(--am-ink-secondary);
  cursor: pointer;
  transition: background 0.16s ease, color 0.16s ease, border-color 0.16s ease;
}
.cat-btn:hover {
  background: var(--am-surface-muted);
  color: var(--am-primary);
}
.cat-btn.active {
  background: var(--am-primary-soft);
  border-color: rgba(59, 130, 246, 0.35);
  color: var(--am-primary);
}
.cat-svg {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 48px;
  height: 22px;
  flex-shrink: 0;
}
.cat-svg svg {
  width: 100%;
  height: 100%;
}
.cat-label {
  display: inline-flex;
  align-items: center;
  gap: 2px;
  font-size: 13.5px;
  font-weight: 600;
  white-space: nowrap;
}
.cat-caret {
  opacity: 0.65;
}
.cat-dropdown {
  position: absolute;
  top: 100%;
  left: 50%;
  transform: translateX(-50%);
  padding-top: 6px;
  z-index: 40;
  min-width: 158px;
}
.cat-dropdown::before {
  content: "";
  position: absolute;
  inset: 6px 0 0 0;
  background: var(--am-surface-solid);
  border: 1px solid var(--am-border-strong);
  border-radius: 10px;
  box-shadow: var(--am-shadow-md);
  z-index: -1;
}
.cat-sub-btn {
  display: block;
  width: 100%;
  text-align: left;
  padding: 8px 14px;
  border: none;
  background: transparent;
  font-size: 12.5px;
  color: var(--am-ink-secondary);
  cursor: pointer;
  white-space: nowrap;
}
.cat-sub-btn:first-child {
  margin-top: 4px;
}
.cat-sub-btn:last-child {
  margin-bottom: 4px;
}
.cat-sub-btn:hover {
  background: var(--am-bg);
  color: var(--am-primary);
}
.cat-sub-btn.active {
  color: var(--am-primary);
  font-weight: 650;
  background: var(--am-primary-soft);
}
@media (max-width: 900px) {
  .cat-item-wrap {
    flex: 1 1 30%;
  }
  .cat-svg {
    width: 38px;
  }
  .cat-label {
    font-size: 12.5px;
  }
}
</style>
