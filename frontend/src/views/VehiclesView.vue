<template>
  <div class="am-page">
    <div class="am-page-header">
      <div>
        <h1 class="am-page-title">汽车结构化数据库</h1>
        <p class="am-page-subtitle">
          共收录 {{ total }} 款经公开资料核实的中国市场在售车型版本，精确区分年款、配置与官方指导价
        </p>
      </div>
      <div class="view-switch">
        <el-button type="primary" plain size="small" @click="openRankDrawer">
          <SlidersHorizontal :size="14" style="margin-right: 5px" />
          加权智能评分 (Tool 7)
        </el-button>
        <el-radio-group v-model="viewMode" size="small">
          <el-radio-button value="card"><LayoutGrid :size="14" /> 卡片</el-radio-button>
          <el-radio-button value="list"><List :size="14" /> 列表</el-radio-button>
        </el-radio-group>
      </div>
    </div>

    <!-- 汽车之家风格：车型分类图标快捷筛选栏 -->
    <VehicleCategoryBar
      :body-type="filters.body_type"
      :segment="filters.segment"
      :powertrain-type="filters.powertrain_type"
      @select="onCategorySelect"
    />

    <!-- 多维筛选面板 -->
    <section class="filter-bar am-card">
      <div class="filter-grid">
        <el-input v-model="filters.keyword" placeholder="搜索品牌、车系、配置（如 座椅通风/L2）" clearable @keyup.enter="applyFilters" />
        <el-select v-model="filters.brand" placeholder="全部品牌" clearable @change="applyFilters">
          <el-option v-for="b in meta.brands" :key="b" :label="b" :value="b" />
        </el-select>
        <el-select v-model="filters.powertrain_type" placeholder="全部动力" clearable @change="applyFilters">
          <el-option label="新能源（纯电/插混/增程）" value="新能源" />
          <el-option v-for="p in meta.powertrain_types" :key="p" :label="p" :value="p" />
        </el-select>
        <el-select v-model="filters.body_type" placeholder="车身形式" clearable @change="applyFilters">
          <el-option v-for="b in meta.body_types" :key="b" :label="b" :value="b" />
        </el-select>
        <el-select v-model="filters.segment" placeholder="车型级别" clearable @change="applyFilters">
          <el-option v-for="s in meta.segments" :key="s" :label="s" :value="s" />
        </el-select>
        <el-select v-model="filters.seats" placeholder="座位数" clearable @change="applyFilters">
          <el-option v-for="s in meta.seats" :key="s" :label="`${s}座及以上`" :value="s" />
        </el-select>
      </div>

      <div class="filter-row-2">
        <div class="range-box">
          <span>指导价：{{ priceRange[0] }}万 - {{ priceRange[1] }}万</span>
          <el-slider v-model="priceRange" range :min="5" :max="100" :step="1" @change="applyFilters" />
        </div>
        <div class="range-box">
          <span>最低纯电续航：{{ filters.min_range_km || 0 }} km</span>
          <el-slider v-model="filters.min_range_km" :min="0" :max="800" :step="50" @change="applyFilters" />
        </div>
        <el-checkbox v-model="filters.fast_charge_only" @change="applyFilters">仅看支持直流快充</el-checkbox>
        <el-select v-model="filters.sort_by" style="width: 155px" @change="applyFilters">
          <el-option label="价格从低到高" value="msrp_asc" />
          <el-option label="价格从高到低" value="msrp_desc" />
          <el-option label="续航从高到低" value="range_desc" />
          <el-option label="轴距从大到小" value="wheelbase_desc" />
          <el-option label="功率从高到低" value="power_desc" />
        </el-select>
        <el-button @click="resetFilters">重置</el-button>
        <el-button type="primary" @click="applyFilters">筛选</el-button>
      </div>
    </section>

    <!-- 卡片模式 -->
    <section v-if="viewMode === 'card'" v-loading="loading">
      <div v-if="items.length" class="vehicle-grid">
        <VehicleCard v-for="v in items" :key="v.vehicle_id" :vehicle="v" @detail="openDetail" />
      </div>
      <el-empty v-else description="没有符合当前筛选条件的车型，请适当放宽条件" />
    </section>

    <!-- 列表模式 -->
    <section v-else class="am-card" style="padding: 12px" v-loading="loading">
      <el-table :data="items" stripe style="width: 100%">
        <el-table-column label="车型与配置版本" min-width="250">
          <template #default="{ row }">
            <div class="tbl-car" @click="openDetail(row)">
              <img :src="row.image_url" class="tbl-thumb" />
              <div>
                <div class="tbl-name">{{ row.brand }} {{ row.series }} ({{ row.year }}款)</div>
                <div class="tbl-trim">{{ row.trim }}</div>
              </div>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="指导价(万)" width="105" align="right">
          <template #default="{ row }">
            <strong class="tabular-nums" style="color: var(--am-primary)">{{ row.msrp_wan.toFixed(2) }}</strong>
          </template>
        </el-table-column>
        <el-table-column prop="powertrain_type" label="动力" width="90" />
        <el-table-column prop="segment" label="级别" width="100" />
        <el-table-column label="轴距" width="95">
          <template #default="{ row }"><span class="tabular-nums">{{ row.wheelbase_mm }}mm</span></template>
        </el-table-column>
        <el-table-column label="纯电续航" width="135">
          <template #default="{ row }">
            <span class="tabular-nums">
              {{ row.range_km ? `${row.range_km}km (${row.range_standard})` : "无" }}
            </span>
          </template>
        </el-table-column>
        <el-table-column label="直流快充" width="95">
          <template #default="{ row }">
            <el-tag :type="row.fast_charge_supported ? 'success' : 'info'" size="small">
              {{ row.fast_charge_supported ? "支持" : "不支持" }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="180" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" @click="openDetail(row)">详情</el-button>
            <el-button link type="primary" @click="store.toggleCompare(row.vehicle_id)">
              {{ store.compareIds.includes(row.vehicle_id) ? "移除对比" : "加入对比" }}
            </el-button>
            <el-button link @click="store.toggleFavorite(row.vehicle_id)">
              {{ store.favoriteIds.includes(row.vehicle_id) ? "已收藏" : "收藏" }}
            </el-button>
          </template>
        </el-table-column>
      </el-table>
    </section>

    <div class="pager">
      <el-pagination
        v-model:current-page="page"
        :page-size="pageSize"
        :total="total"
        layout="total, prev, pager, next"
        background
        @current-change="fetchData"
      />
    </div>

    <!-- 车辆完整参数详情抽屉 -->
    <el-drawer v-model="detailOpen" :title="detailTitle" size="580px">
      <div v-if="activeVehicle" class="detail-wrap">
        <!-- 多角度 / 多配色实拍图库浏览器 -->
        <div class="detail-gallery">
          <div class="dg-stage">
            <el-image
              :src="activeGalleryPhoto.url"
              :preview-src-list="activeGallery.map((g: any) => g.url)"
              :initial-index="detailPhotoIdx"
              fit="cover"
              class="detail-img"
              preview-teleported
            />
            <span v-if="activeGalleryPhoto.label" class="dg-label">{{ activeGalleryPhoto.label }}</span>
            <span class="dg-counter tabular-nums">{{ detailPhotoIdx + 1 }} / {{ activeGallery.length }}</span>
            <template v-if="activeGallery.length > 1">
              <button class="dg-nav dg-prev" type="button" @click="stepDetailPhoto(-1)" title="上一张">
                <ChevronLeft :size="18" />
              </button>
              <button class="dg-nav dg-next" type="button" @click="stepDetailPhoto(1)" title="下一张">
                <ChevronRight :size="18" />
              </button>
            </template>
          </div>
          <div v-if="activeGallery.length > 1" class="dg-thumbs">
            <button
              v-for="(item, idx) in activeGallery"
              :key="item.url"
              type="button"
              class="dg-thumb"
              :class="{ active: idx === detailPhotoIdx }"
              @click="detailPhotoIdx = idx"
            >
              <img :src="item.url" :alt="item.label || `实拍图 ${idx + 1}`" />
              <span>{{ item.label || `图 ${idx + 1}` }}</span>
            </button>
          </div>
        </div>
        <div class="detail-attr">
          {{ activeGalleryPhoto.attribution || activeVehicle.image_attribution }}（点击大图可全屏预览）
        </div>

        <div class="detail-price-row">
          <div>
            <div class="dp-main tabular-nums">{{ activeVehicle.msrp_wan.toFixed(2) }} 万元</div>
            <div class="dp-sub">{{ activeVehicle.price_type }} · ID: {{ activeVehicle.vehicle_id }}</div>
          </div>
          <div style="display: flex; gap: 8px">
            <el-button type="primary" @click="store.toggleCompare(activeVehicle.vehicle_id)">
              {{ store.compareIds.includes(activeVehicle.vehicle_id) ? "已加入对比" : "加入对比" }}
            </el-button>
            <el-button @click="goCalculator(activeVehicle)">算用车成本</el-button>
          </div>
        </div>

        <el-descriptions :column="2" border size="small" style="margin-top: 14px">
          <el-descriptions-item label="品牌 / 车系">{{ activeVehicle.brand }} {{ activeVehicle.series }}</el-descriptions-item>
          <el-descriptions-item label="年款 / 版本">{{ activeVehicle.year }}款 {{ activeVehicle.trim }}</el-descriptions-item>
          <el-descriptions-item label="动力类型">{{ activeVehicle.powertrain_type }}</el-descriptions-item>
          <el-descriptions-item label="驱动方式">{{ activeVehicle.drive_type || "暂无资料" }}</el-descriptions-item>
          <el-descriptions-item label="长×宽×高">{{ activeVehicle.length_mm }}×{{ activeVehicle.width_mm }}×{{ activeVehicle.height_mm }} mm</el-descriptions-item>
          <el-descriptions-item label="轴距 / 座位数">{{ activeVehicle.wheelbase_mm }} mm / {{ activeVehicle.seats }}座</el-descriptions-item>
          <el-descriptions-item label="发动机参数">{{ activeVehicle.engine_spec || "无（纯电）" }}</el-descriptions-item>
          <el-descriptions-item label="系统功率/扭矩">{{ activeVehicle.system_power_kw || "暂无" }}kW / {{ activeVehicle.system_torque_nm || "暂无" }}N·m</el-descriptions-item>
          <el-descriptions-item label="电池容量/类型">{{ activeVehicle.battery_kwh ? `${activeVehicle.battery_kwh}kWh` : "无" }} {{ activeVehicle.battery_type || "" }}</el-descriptions-item>
          <el-descriptions-item label="纯电续航">{{ activeVehicle.range_km ? `${activeVehicle.range_km}km (${activeVehicle.range_standard})` : "暂无/非插电" }}</el-descriptions-item>
          <el-descriptions-item label="官方油耗">{{ activeVehicle.fuel_consumption_l_100km ? `${activeVehicle.fuel_consumption_l_100km}L/100km (${activeVehicle.fuel_consumption_standard || ""})` : "不适用" }}</el-descriptions-item>
          <el-descriptions-item label="官方电耗">{{ activeVehicle.electric_consumption_kwh_100km ? `${activeVehicle.electric_consumption_kwh_100km}kWh/100km` : "不适用" }}</el-descriptions-item>
          <el-descriptions-item label="直流快充" :span="2">{{ activeVehicle.fast_charge_spec || "不支持" }}</el-descriptions-item>
          <el-descriptions-item label="舒适配置" :span="2">{{ (activeVehicle.comfort_features || []).join("、") || "暂无资料" }}</el-descriptions-item>
          <el-descriptions-item label="辅助驾驶" :span="2">{{ (activeVehicle.adas_features || []).join("、") || "暂无资料" }}</el-descriptions-item>
          <el-descriptions-item label="客观优势" :span="2">{{ (activeVehicle.pros || []).join("；") || "暂无" }}</el-descriptions-item>
          <el-descriptions-item label="版本限制/不足" :span="2">{{ (activeVehicle.cons || []).join("；") || "暂无" }}</el-descriptions-item>
          <el-descriptions-item label="官方数据来源" :span="2">
            <a :href="activeVehicle.source_url" target="_blank" rel="noopener">{{ activeVehicle.source_url }}</a>
            （核验日期：{{ activeVehicle.collected_at }}）
          </el-descriptions-item>
        </el-descriptions>
      </div>
    </el-drawer>
    <!-- Tool 7: 个性化硬约束 + 8 维加权可解释评分抽屉 -->
    <el-drawer v-model="rankDrawer" title="个性化硬约束 + 加权综合评分（Tool 7 · rank_vehicles）" size="700px">
      <div class="rank-wrap">
        <div class="rank-section">
          <div class="rs-title">一、硬性约束条件（严格先过滤，绝不擅自放宽）</div>
          <div class="rank-hard-grid">
            <div>
              <label>预算上限（万元）</label>
              <el-input-number v-model="rankForm.max_price_wan" :min="5" :max="100" :step="1" size="small" style="width: 100%" />
            </div>
            <div>
              <label>最少座位数</label>
              <el-select v-model="rankForm.min_seats" size="small" clearable placeholder="不限" style="width: 100%">
                <el-option label="5 座及以上" :value="5" />
                <el-option label="7 座" :value="7" />
              </el-select>
            </div>
            <div>
              <label>最低纯电续航（km）</label>
              <el-input-number v-model="rankForm.min_range_km" :min="0" :max="800" :step="50" size="small" style="width: 100%" />
            </div>
            <div>
              <label>动力类型（多选）</label>
              <el-select v-model="rankForm.powertrain_types" multiple collapse-tags size="small" placeholder="全部动力" style="width: 100%">
                <el-option v-for="p in meta.powertrain_types" :key="p" :label="p" :value="p" />
              </el-select>
            </div>
            <div>
              <label>车身形式（多选）</label>
              <el-select v-model="rankForm.body_types" multiple collapse-tags size="small" placeholder="全部车身" style="width: 100%">
                <el-option v-for="b in meta.body_types" :key="b" :label="b" :value="b" />
              </el-select>
            </div>
            <div style="display: flex; align-items: flex-end; padding-bottom: 4px">
              <el-checkbox v-model="rankForm.require_fast_charge">仅看支持直流快充</el-checkbox>
            </div>
          </div>
        </div>

        <div class="rank-section">
          <div class="rs-head">
            <span class="rs-title">二、8 维度偏好权重（后端自动归一化）</span>
            <div class="preset-btns">
              <el-button size="small" link type="primary" @click="applyWeightPreset('family')">家用均衡</el-button>
              <el-button size="small" link type="primary" @click="applyWeightPreset('value')">性价比优先</el-button>
              <el-button size="small" link type="primary" @click="applyWeightPreset('space')">空间续航优先</el-button>
              <el-button size="small" link type="primary" @click="applyWeightPreset('tech')">动力配置优先</el-button>
            </div>
          </div>
          <div class="weights-grid tabular-nums">
            <div v-for="dim in weightDims" :key="dim.key" class="w-item">
              <div class="w-lbl">
                <span>{{ dim.label }}</span>
                <strong>{{ rankWeights[dim.key] }}%</strong>
              </div>
              <el-slider v-model="rankWeights[dim.key]" :min="0" :max="50" :step="2" size="small" />
            </div>
          </div>
          <div style="display: flex; justify-content: flex-end; margin-top: 8px">
            <el-button type="primary" :loading="rankLoading" @click="runRank">重新计算综合评分</el-button>
          </div>
        </div>

        <div class="rank-section" v-if="rankResult" v-loading="rankLoading">
          <div class="rs-head">
            <span class="rs-title">三、可解释综合评分排序结果</span>
            <span class="rank-meta tabular-nums">
              符合硬约束 <strong>{{ rankResult.eligible_count }}</strong> 款 · 淘汰 {{ rankResult.rejected_count || 0 }} 款
            </span>
          </div>

          <el-alert
            v-if="!rankResult.ranked?.length"
            type="warning"
            :closable="false"
            show-icon
            :title="rankResult.message || '无车型满足全部硬性约束，未擅自放宽条件'"
          />

          <div v-else class="rank-list">
            <div v-for="(item, idx) in rankResult.ranked" :key="item.vehicle_id" class="rank-card">
              <div class="rc-top">
                <div class="rc-left">
                  <span class="rc-medal tabular-nums" :class="{ gold: idx === 0 }">#{{ idx + 1 }}</span>
                  <div>
                    <div class="rc-name">{{ item.name }}</div>
                    <div class="rc-sub tabular-nums">
                      官方指导价 <strong>{{ item.msrp_wan.toFixed(2) }}万</strong> · {{ item.powertrain_type }} ·
                      轴距 {{ item.wheelbase_mm || "暂无" }}mm
                      <span v-if="item.range_km"> · 续航 {{ item.range_km }}km ({{ item.range_standard }})</span>
                    </div>
                  </div>
                </div>
                <div class="rc-score-box tabular-nums">
                  <div class="rc-score">{{ item.total_score.toFixed(1) }}</div>
                  <div class="rc-score-lbl">综合得分</div>
                </div>
              </div>

              <div class="rc-bars tabular-nums">
                <div v-for="dim in weightDims" :key="dim.key" class="rc-bar-item">
                  <span class="rc-b-lbl">{{ dim.label }}</span>
                  <div class="rc-b-track">
                    <div class="rc-b-fill" :style="{ width: `${Math.min(100, item.dimension_scores?.[dim.key] || 0)}%` }"></div>
                  </div>
                  <span class="rc-b-val">{{ (item.dimension_scores?.[dim.key] || 0).toFixed(0) }}</span>
                </div>
              </div>

              <div class="rc-foot">
                <span v-if="item.missing_fields?.length" class="rc-miss">
                  缺失字段（计0分）：{{ item.missing_fields.join("、") }}
                </span>
                <span v-else class="rc-ok">8 维真实字段完整参与评分</span>
                <div style="display: flex; gap: 6px">
                  <el-button size="small" link type="primary" @click="openDetailById(item.vehicle_id)">详情</el-button>
                  <el-button size="small" link type="primary" @click="store.toggleCompare(item.vehicle_id)">
                    {{ store.compareIds.includes(item.vehicle_id) ? "移除对比" : "加入对比" }}
                  </el-button>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </el-drawer>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import { ChevronLeft, ChevronRight, LayoutGrid, List, SlidersHorizontal } from "lucide-vue-next";
import { api } from "@/api/client";
import { useAppStore } from "@/stores/appStore";
import VehicleCard from "@/components/VehicleCard.vue";
import VehicleCategoryBar, { type CategorySelection } from "@/components/VehicleCategoryBar.vue";

const route = useRoute();
const router = useRouter();
const store = useAppStore();

const loading = ref(false);
const viewMode = ref<"card" | "list">("card");
const items = ref<any[]>([]);
const total = ref(0);
const page = ref(1);
const pageSize = 12;

const meta = reactive<any>({
  brands: [],
  powertrain_types: [],
  body_types: [],
  segments: [],
  seats: [],
});

const priceRange = ref<[number, number]>([5, 100]);
const filters = reactive<any>({
  keyword: "",
  brand: "",
  powertrain_type: "",
  body_type: "",
  segment: "",
  seats: null,
  min_range_km: 0,
  fast_charge_only: false,
  sort_by: "msrp_asc",
});

const detailOpen = ref(false);
const activeVehicle = ref<any>(null);
const detailPhotoIdx = ref(0);
const activeGallery = computed<Array<{ url: string; label?: string; attribution?: string }>>(() => {
  const v = activeVehicle.value;
  if (!v) return [];
  if (Array.isArray(v.gallery) && v.gallery.length) return v.gallery;
  return v.image_url
    ? [{ url: v.image_url, label: "主图 · 外观实拍", attribution: v.image_attribution }]
    : [];
});
const activeGalleryPhoto = computed(
  () => activeGallery.value[detailPhotoIdx.value] || { url: activeVehicle.value?.image_url || "", label: "" }
);
function stepDetailPhoto(delta: number) {
  const n = activeGallery.value.length;
  if (n <= 1) return;
  detailPhotoIdx.value = (detailPhotoIdx.value + delta + n) % n;
}
const detailTitle = computed(() =>
  activeVehicle.value
    ? `${activeVehicle.value.brand} ${activeVehicle.value.series} ${activeVehicle.value.trim}`
    : "车型详情"
);

// Tool 7: 个性化加权评分抽屉状态
const rankDrawer = ref(false);
const rankLoading = ref(false);
const rankResult = ref<any>(null);
const weightDims = [
  { key: "price", label: "价格" },
  { key: "space", label: "空间" },
  { key: "range", label: "续航" },
  { key: "energy", label: "能耗" },
  { key: "power", label: "动力" },
  { key: "comfort", label: "舒适" },
  { key: "cost", label: "成本" },
  { key: "features", label: "配置" },
];
const rankForm = reactive<any>({
  max_price_wan: 15,
  min_seats: 5,
  min_range_km: 0,
  powertrain_types: ["纯电", "插电混动", "增程"],
  body_types: ["SUV"],
  require_fast_charge: true,
  top_n: 8,
});
const rankWeights = reactive<Record<string, number>>({
  price: 20,
  space: 18,
  range: 16,
  energy: 12,
  power: 10,
  comfort: 10,
  cost: 8,
  features: 6,
});

function applyWeightPreset(name: string) {
  const presets: Record<string, Record<string, number>> = {
    family: { price: 20, space: 18, range: 16, energy: 12, power: 10, comfort: 10, cost: 8, features: 6 },
    value: { price: 34, space: 14, range: 12, energy: 14, power: 4, comfort: 6, cost: 12, features: 4 },
    space: { price: 12, space: 28, range: 24, energy: 10, power: 6, comfort: 10, cost: 6, features: 4 },
    tech: { price: 10, space: 10, range: 14, energy: 8, power: 24, comfort: 14, cost: 4, features: 16 },
  };
  Object.assign(rankWeights, presets[name] || presets.family);
  runRank();
}

async function runRank() {
  rankLoading.value = true;
  try {
    rankResult.value = await api.rankVehicles({
      max_price_wan: rankForm.max_price_wan || undefined,
      min_seats: rankForm.min_seats || undefined,
      min_range_km: rankForm.min_range_km > 0 ? rankForm.min_range_km : undefined,
      powertrain_types: rankForm.powertrain_types?.length ? rankForm.powertrain_types : undefined,
      body_types: rankForm.body_types?.length ? rankForm.body_types : undefined,
      require_fast_charge: rankForm.require_fast_charge,
      weights: { ...rankWeights },
      top_n: rankForm.top_n,
    });
  } finally {
    rankLoading.value = false;
  }
}

function openRankDrawer() {
  rankDrawer.value = true;
  runRank();
}

async function openDetailById(vid: string) {
  const local = items.value.find((x) => x.vehicle_id === vid);
  if (local) {
    openDetail(local);
    return;
  }
  const full = await api.getVehicleDetail(vid);
  openDetail(full);
}

async function fetchData() {
  loading.value = true;
  try {
    const res = await api.getVehicles({
      ...filters,
      price_min: priceRange.value[0] > 5 ? priceRange.value[0] : undefined,
      price_max: priceRange.value[1] < 100 ? priceRange.value[1] : undefined,
      min_range_km: filters.min_range_km > 0 ? filters.min_range_km : undefined,
      fast_charge_only: filters.fast_charge_only ? true : undefined,
      page: page.value,
      page_size: pageSize,
    });
    items.value = res.items || [];
    total.value = res.total || 0;
  } finally {
    loading.value = false;
  }
}

function applyFilters() {
  page.value = 1;
  fetchData();
}

function onCategorySelect(sel: CategorySelection) {
  filters.body_type = sel.body_type || "";
  filters.segment = sel.segment || "";
  filters.powertrain_type = sel.powertrain_type || "";
  applyFilters();
}

function resetFilters() {
  Object.assign(filters, {
    keyword: "",
    brand: "",
    powertrain_type: "",
    body_type: "",
    segment: "",
    seats: null,
    min_range_km: 0,
    fast_charge_only: false,
    sort_by: "msrp_asc",
  });
  priceRange.value = [5, 100];
  applyFilters();
}

function openDetail(v: any) {
  activeVehicle.value = v;
  detailPhotoIdx.value = 0;
  detailOpen.value = true;
}

function goCalculator(v: any) {
  detailOpen.value = false;
  router.push({ path: "/calculator", query: { vehicle_id: v.vehicle_id } });
}

onMounted(async () => {
  try {
    Object.assign(meta, await api.getVehicleFilters());
  } catch {
    // ignore
  }
  // 支持从首页车型图标栏与品牌墙带参数跳转过来自动应用筛选
  if (typeof route.query.brand === "string") filters.brand = route.query.brand;
  if (typeof route.query.body_type === "string") filters.body_type = route.query.body_type;
  if (typeof route.query.segment === "string") filters.segment = route.query.segment;
  if (typeof route.query.powertrain_type === "string") filters.powertrain_type = route.query.powertrain_type;
  if (typeof route.query.brand === "string") filters.brand = route.query.brand;

  await fetchData();
  const detailId = route.query.detail as string | undefined;
  if (detailId) {
    try {
      openDetail(await api.getVehicleDetail(detailId));
    } catch {
      // ignore
    }
  }
});
</script>

<style scoped>
.filter-bar {
  padding: 16px 18px;
  margin-bottom: 18px;
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.filter-grid {
  display: grid;
  grid-template-columns: 1.5fr repeat(5, 1fr);
  gap: 10px;
}
.filter-row-2 {
  display: flex;
  align-items: center;
  gap: 18px;
  flex-wrap: wrap;
}
.range-box {
  width: 220px;
  font-size: 12.5px;
  color: var(--am-ink-secondary);
}
.vehicle-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(270px, 1fr));
  gap: 16px;
}
.pager {
  display: flex;
  justify-content: center;
  margin-top: 24px;
}
.tbl-car {
  display: flex;
  align-items: center;
  gap: 10px;
  cursor: pointer;
}
.tbl-thumb {
  width: 72px;
  height: 44px;
  object-fit: cover;
  border-radius: 6px;
  background: #f1f5f9;
}
.tbl-name {
  font-weight: 650;
  color: var(--am-ink);
}
.tbl-trim {
  font-size: 12px;
  color: var(--am-ink-muted);
}
.detail-gallery {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.dg-stage {
  position: relative;
  border-radius: 10px;
  overflow: hidden;
  background: #f1f5f9;
}
.detail-img {
  width: 100%;
  aspect-ratio: 16/9;
  display: block;
  cursor: zoom-in;
}
.dg-label {
  position: absolute;
  left: 10px;
  bottom: 10px;
  background: rgba(15, 23, 42, 0.78);
  color: #ffffff;
  font-size: 11.5px;
  font-weight: 600;
  padding: 3px 9px;
  border-radius: 6px;
  pointer-events: none;
}
.dg-counter {
  position: absolute;
  right: 10px;
  bottom: 10px;
  background: rgba(15, 23, 42, 0.78);
  color: #ffffff;
  font-size: 11.5px;
  font-weight: 600;
  padding: 3px 9px;
  border-radius: 999px;
  pointer-events: none;
}
.dg-nav {
  position: absolute;
  top: 50%;
  transform: translateY(-50%);
  width: 32px;
  height: 32px;
  border-radius: 50%;
  border: none;
  background: rgba(15, 23, 42, 0.65);
  color: #ffffff;
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
}
.dg-nav:hover {
  background: var(--am-primary);
}
.dg-prev {
  left: 10px;
}
.dg-next {
  right: 10px;
}
.dg-thumbs {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 8px;
}
.dg-thumb {
  border: 2px solid transparent;
  border-radius: 8px;
  overflow: hidden;
  padding: 0;
  background: var(--am-surface-soft);
  cursor: pointer;
  display: flex;
  flex-direction: column;
  text-align: left;
  transition: border-color 0.15s ease;
}
.dg-thumb.active {
  border-color: var(--am-primary);
}
.dg-thumb img {
  width: 100%;
  aspect-ratio: 16/10;
  object-fit: cover;
  display: block;
}
.dg-thumb span {
  font-size: 11px;
  color: var(--am-ink-secondary);
  padding: 3px 6px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.detail-attr {
  font-size: 11.5px;
  color: var(--am-ink-muted);
  margin-top: 6px;
}
.detail-price-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-top: 12px;
  padding: 12px 14px;
  background: var(--am-bg);
  border-radius: 10px;
}
.dp-main {
  font-size: 22px;
  font-weight: 750;
  color: var(--am-primary);
}
.dp-sub {
  font-size: 12px;
  color: var(--am-ink-muted);
}
.view-switch {
  display: flex;
  align-items: center;
  gap: 10px;
}
.rank-wrap {
  display: flex;
  flex-direction: column;
  gap: 16px;
}
.rank-section {
  background: var(--am-bg);
  border: 1px solid var(--am-border);
  border-radius: 10px;
  padding: 14px 16px;
}
.rs-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 10px;
  flex-wrap: wrap;
}
.rs-title {
  font-size: 13.5px;
  font-weight: 700;
  color: var(--am-ink);
  margin-bottom: 10px;
}
.rs-head .rs-title {
  margin-bottom: 0;
}
.rank-hard-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 10px;
}
.rank-hard-grid label {
  display: block;
  font-size: 12px;
  color: var(--am-ink-muted);
  margin-bottom: 4px;
}
.weights-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 8px 14px;
}
.w-lbl {
  display: flex;
  justify-content: space-between;
  font-size: 12px;
  color: var(--am-ink-secondary);
}
.rank-meta {
  font-size: 12px;
  color: var(--am-ink-muted);
}
.rank-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.rank-card {
  background: var(--am-surface);
  border: 1px solid var(--am-border);
  border-radius: 10px;
  padding: 12px 14px;
}
.rc-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 10px;
}
.rc-left {
  display: flex;
  align-items: center;
  gap: 10px;
}
.rc-medal {
  width: 30px;
  height: 30px;
  border-radius: 8px;
  background: var(--am-surface-muted);
  color: var(--am-ink);
  font-weight: 750;
  font-size: 13px;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}
.rc-medal.gold {
  background: var(--am-primary);
  color: #ffffff;
}
.rc-name {
  font-size: 14px;
  font-weight: 700;
  color: var(--am-ink);
}
.rc-sub {
  font-size: 12px;
  color: var(--am-ink-muted);
  margin-top: 2px;
}
.rc-score-box {
  text-align: right;
  flex-shrink: 0;
}
.rc-score {
  font-size: 22px;
  font-weight: 800;
  color: var(--am-primary);
  line-height: 1.1;
}
.rc-score-lbl {
  font-size: 11px;
  color: var(--am-ink-muted);
}
.rc-bars {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 6px 12px;
  margin-top: 10px;
  padding-top: 10px;
  border-top: 1px solid var(--am-border);
}
.rc-bar-item {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 11.5px;
}
.rc-b-lbl {
  color: var(--am-ink-muted);
  width: 26px;
  flex-shrink: 0;
}
.rc-b-track {
  flex: 1;
  height: 6px;
  background: #e2e8f0;
  border-radius: 999px;
  overflow: hidden;
}
.rc-b-fill {
  height: 100%;
  background: var(--am-primary);
  border-radius: 999px;
}
.rc-b-val {
  width: 22px;
  text-align: right;
  color: var(--am-ink-secondary);
  font-weight: 600;
}
.rc-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-top: 8px;
  font-size: 11.5px;
}
.rc-miss {
  color: var(--am-warning);
}
.rc-ok {
  color: var(--am-success);
}
@media (max-width: 1200px) {
  .filter-grid { grid-template-columns: repeat(3, 1fr); }
  .vehicle-grid { grid-template-columns: repeat(2, 1fr); }
}
</style>
