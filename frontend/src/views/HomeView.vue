<template>
  <div class="am-page">
    <section
      class="showroom-hero"
      @mouseenter="pauseHero = true"
      @mouseleave="pauseHero = false"
    >
      <div class="sh-left">
        <div class="sh-top-badges">
          <div class="sh-eyebrow">
            <Sparkles :size="13" />
            <span>AutoMind · 混合检索 RAG × 8 工具自主决策</span>
          </div>
          <div class="sh-live-pill">
            <span class="sh-live-dot"></span>
            <span class="tabular-nums">100 款实车参数在线</span>
          </div>
        </div>

        <h1 class="sh-title">
          智驾优选
          <span class="sh-title-en">AutoMind</span>
        </h1>
        <p class="sh-desc">
          说出你的预算、通勤里程、充电条件与空间偏好，AI 将自主筛选 100 款真实车型、核查官方技术手册并精确测算五年持有成本。
        </p>

        <!-- 磨砂悬浮 AI 选车输入舱（动态打字机引导提示） -->
        <div class="sh-composer">
          <el-input
            v-model="query"
            type="textarea"
            :rows="2"
            resize="none"
            :placeholder="typedPlaceholder || '输入你的购车预算、通勤距离或想对比的车型...'"
            @keydown.enter.exact.prevent="launchChat()"
          />
          <div class="sh-composer-bar">
            <span class="sh-composer-hint">支持自然语言多轮追问 · 原生深度思考与真实成本精算</span>
            <button type="button" class="sh-send-btn" @click="launchChat()">
              <Send :size="14" />
              <span>开始智能选车</span>
            </button>
          </div>
        </div>

        <!-- 暗色玻璃快捷场景胶囊 -->
        <div class="sh-chips">
          <button
            v-for="chip in quickDemands"
            :key="chip.label"
            type="button"
            class="sh-chip"
            @click="launchChat(chip.prompt)"
          >
            {{ chip.label }}
          </button>
        </div>
      </div>

      <!-- 右侧：电影级 Ken Burns 实车展台轮播 -->
      <div class="sh-right">
        <div class="sh-stage" @click="openSpotlightVehicle(activeSpotlight)">
          <div class="sh-photos" :class="{ crossfade: previousIdx !== -1 }">
            <img
              v-for="(car, idx) in showroomSpotlights"
              :key="`${car.vehicle_id}-${photos[idx].attempt}`"
              :src="car.image_url"
              :alt="`${car.brand} ${car.series}`"
              :aria-hidden="idx !== spotlightIdx"
              :fetchpriority="idx === 0 ? 'high' : 'auto'"
              decoding="async"
              class="sh-stage-img"
              :class="{ current: idx === spotlightIdx && photos[idx].ready, previous: idx === previousIdx }"
              @load="photoLoaded(idx, $event)"
              @error="photoFailed(idx)"
            />
            <span v-if="!photos[spotlightIdx].ready" class="sh-photo-status" role="status">
              {{ photos[spotlightIdx].failed ? "暂时无法显示车图，点击下方车型重试" : "正在加载车图…" }}
            </span>
          </div>
          <div class="sh-stage-vignette"></div>

          <div class="sh-stage-top">
            <span class="sh-stage-tag">{{ activeSpotlight.tagline }}</span>
            <span class="sh-stage-index tabular-nums">
              0{{ spotlightIdx + 1 }} / 0{{ showroomSpotlights.length }}
            </span>
          </div>

          <div class="sh-stage-bottom">
            <div class="sh-stage-meta">
              <div class="sh-stage-brand">{{ activeSpotlight.brand }} {{ activeSpotlight.series }}</div>
              <div class="sh-stage-spec tabular-nums">
                {{ activeSpotlight.powertrain }} · {{ activeSpotlight.spec }}
              </div>
            </div>
            <div class="sh-stage-cta">
              <div class="sh-stage-price tabular-nums">
                {{ activeSpotlight.msrp }}<span>万</span>
              </div>
              <span class="sh-stage-link">
                查看详情 <ArrowUpRight :size="13" />
              </span>
            </div>
          </div>
        </div>

        <!-- 带实时动态进度条的 4 车切换指示器 -->
        <div class="sh-stage-dots">
          <button
            v-for="(car, idx) in showroomSpotlights"
            :key="car.vehicle_id"
            type="button"
            class="sh-stage-tab"
            :class="{ active: idx === spotlightIdx, paused: pauseHero || requestedIdx !== spotlightIdx }"
            :aria-pressed="idx === spotlightIdx"
            :aria-busy="idx === requestedIdx && !photos[idx].ready && !photos[idx].failed"
            @click="selectSpotlight(idx)"
          >
            <span class="sh-tab-track">
              <span
                v-if="idx === spotlightIdx"
                :key="`${spotlightIdx}-${progressKey}`"
                class="sh-tab-fill"
                @animationend="advanceSpotlight"
              ></span>
            </span>
            <span class="sh-tab-name">
              {{ car.brand }} {{ car.series }}
              <template v-if="photos[idx].failed"> · 重试</template>
              <template v-else-if="idx === requestedIdx && idx !== spotlightIdx"> · 加载中</template>
            </span>
          </button>
        </div>
      </div>
    </section>

    <!-- 动态实时滚动展厅车型快讯带（悬停即停，点击直达实车详情） -->
    <section class="sh-ticker am-card" aria-label="展厅热门车型快讯">
      <div class="sh-ticker-badge">
        <Zap :size="13" />
        <span>实时展车</span>
      </div>
      <div class="sh-ticker-viewport">
        <div class="sh-ticker-track">
          <button
            v-for="(item, idx) in [...tickerItems, ...tickerItems]"
            :key="`${item.vehicle_id}-${idx}`"
            type="button"
            class="sh-ticker-pill"
            @click="router.push({ path: '/vehicles', query: { detail: item.vehicle_id } })"
          >
            <span class="tk-name">{{ item.name }}</span>
            <span class="tk-spec tabular-nums">{{ item.spec }}</span>
            <span class="tk-price tabular-nums">{{ item.price }}</span>
          </button>
        </div>
      </div>
    </section>

    <!-- 汽车之家风格：车型分类图标快捷选车栏 -->
    <VehicleCategoryBar @select="jumpCategory" />

    <!-- 热门品牌快捷选车墙 -->
    <BrandShowcaseBar
      @select="(brand) => router.push({ path: '/vehicles', query: { brand } })"
      @all="router.push('/vehicles')"
    />

    <!-- 热门问题 + 最近选车对话 -->
    <section class="two-col">
      <div class="am-card panel">
        <div class="panel-head">
          <div class="panel-title">
            <div class="panel-icon blue"><Compass :size="15" /></div>
            <span>热门选车演示问题</span>
          </div>
          <span class="panel-note">点击即刻启动智能体核验</span>
        </div>
        <div class="hot-list">
          <button
            v-for="q in hotQuestions"
            :key="q.title"
            class="hot-item"
            @click="launchChat(q.text)"
          >
            <div class="hot-tag">{{ q.tag }}</div>
            <div class="hot-text">{{ q.text }}</div>
            <ArrowRight :size="15" class="hot-arrow" />
          </button>
        </div>
      </div>

      <div class="am-card panel">
        <div class="panel-head">
          <div class="panel-title">
            <div class="panel-icon slate"><History :size="15" /></div>
            <span>最近选车对话</span>
          </div>
          <el-button
            link
            type="primary"
            @click="router.push({ path: '/chat', query: { new: String(Date.now()) } })"
          >
            新建对话
          </el-button>
        </div>
        <div v-if="store.historyList.length" class="history-list">
          <div
            v-for="item in store.historyList.slice(0, 5)"
            :key="item.session_id"
            class="history-item"
            @click="router.push(`/chat/${item.session_id}`)"
          >
            <div class="history-title">{{ item.title }}</div>
            <div class="history-meta tabular-nums">
              {{ item.message_count }} 条消息 · {{ item.updated_at }}
            </div>
          </div>
        </div>
        <div v-else class="empty-hint">暂无历史对话，点击左侧热门问题或输入您的需求即可开始。</div>
      </div>
    </section>

    <!-- 精选真实车型 -->
    <section class="featured-sec">
      <div class="sec-head">
        <div>
          <h2 class="sec-title">精选热门实测车型</h2>
          <p class="sec-sub">全部数据均来自官方公开配置，严格区分指导价、年款与具体配置版本</p>
        </div>
        <el-button @click="router.push('/vehicles')">
          浏览全部 100 款车型 <ArrowRight :size="14" style="margin-left: 4px" />
        </el-button>
      </div>
      <div class="vehicle-grid">
        <VehicleCard
          v-for="v in featured"
          :key="v.vehicle_id"
          :vehicle="v"
          @detail="router.push({ path: '/vehicles', query: { detail: v.vehicle_id } })"
        />
      </div>
    </section>
  </div>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from "vue";
import { useRouter } from "vue-router";
import {
  ArrowRight,
  ArrowUpRight,
  Compass,
  History,
  Send,
  Sparkles,
  Zap,
} from "lucide-vue-next";
import { api } from "@/api/client";
import { useAppStore } from "@/stores/appStore";
import VehicleCard from "@/components/VehicleCard.vue";
import VehicleCategoryBar, { type CategorySelection } from "@/components/VehicleCategoryBar.vue";
import BrandShowcaseBar from "@/components/BrandShowcaseBar.vue";

const router = useRouter();
const store = useAppStore();
const query = ref("");
const featured = ref<any[]>([]);

// 动态打字机引导占位文案
const typewriterPrompts = [
  "试试问：预算15万元，每天通勤60公里有家充，空间大一点推荐哪三款车？",
  "试试问：小米 SU7 标准版和特斯拉 Model Y 后驱版五年用车成本差多少？",
  "试试问：预算14万以内必须带直流快充、L2智驾和座椅通风的SUV有哪些？",
  "试试问：每年行驶20000公里，百公里油耗7升、油价8元，一年油费多少？",
];
const typedPlaceholder = ref("");
let typeTimer: ReturnType<typeof setTimeout> | null = null;
let promptIdx = 0;
let charIdx = 0;
let deleting = false;

function tickTypewriter() {
  const full = typewriterPrompts[promptIdx];
  if (!deleting) {
    charIdx++;
    typedPlaceholder.value = full.slice(0, charIdx) + (charIdx < full.length ? "▏" : "");
    if (charIdx >= full.length) {
      deleting = true;
      typeTimer = setTimeout(tickTypewriter, 2200);
      return;
    }
    typeTimer = setTimeout(tickTypewriter, 52);
  } else {
    charIdx -= 2;
    if (charIdx <= 0) {
      charIdx = 0;
      deleting = false;
      promptIdx = (promptIdx + 1) % typewriterPrompts.length;
      typedPlaceholder.value = "";
      typeTimer = setTimeout(tickTypewriter, 320);
      return;
    }
    typedPlaceholder.value = full.slice(0, charIdx) + "▏";
    typeTimer = setTimeout(tickTypewriter, 22);
  }
}

const showroomSpotlights = [
  {
    vehicle_id: "xiaomi_su7_2024_standard",
    brand: "小米",
    series: "SU7",
    tagline: "热门科技轿跑",
    powertrain: "纯电",
    spec: "700km CLTC · 澎湃智舱",
    msrp: "21.59",
    image_url: "/static/images/su7_9ab56be1.jpg",
  },
  {
    vehicle_id: "porsche_taycan_2024_rwd",
    brand: "保时捷",
    series: "Taycan",
    tagline: "纯电性能标杆",
    powertrain: "纯电",
    spec: "604km CLTC · 800V 架构",
    msrp: "91.80",
    image_url: "/static/images/porsche_taycan_2024_rwd.jpg",
  },
  {
    vehicle_id: "aito_m9_2024_erev_max",
    brand: "问界",
    series: "M9",
    tagline: "全景智慧旗舰",
    powertrain: "增程",
    spec: "6座大空间 · 华为高阶智驾",
    msrp: "46.98",
    image_url: "/static/images/aito_m9_2024_erev_max.jpg",
  },
  {
    vehicle_id: "zeekr_001_2024_we_95_awd",
    brand: "极氪",
    series: "001",
    tagline: "豪华纯电猎装",
    powertrain: "纯电四驱",
    spec: "675km CLTC · 800V 超充",
    msrp: "26.90",
    image_url: "/static/images/zeekr_001_2024_we_95_awd.jpg",
  },
];

const tickerItems = [
  { vehicle_id: "xiaomi_su7_2024_standard", name: "小米 SU7", spec: "700km CLTC 纯电", price: "21.59万" },
  { vehicle_id: "byd_song_plus_dmi_2025_112_zunrong", name: "比亚迪 宋PLUS DM-i", spec: "综合续航 1500km", price: "15.58万" },
  { vehicle_id: "tesla_modely_2024_rwd", name: "特斯拉 Model Y", spec: "554km CLTC 后驱", price: "24.99万" },
  { vehicle_id: "li_l9_2024_pro", name: "理想 L9", spec: "6座增程旗舰 SUV", price: "40.98万" },
  { vehicle_id: "porsche_taycan_2024_rwd", name: "保时捷 Taycan", spec: "800V 纯电轿跑", price: "91.80万" },
  { vehicle_id: "zeekr_001_2024_we_95_awd", name: "极氪 001", spec: "675km 四驱猎装", price: "26.90万" },
  { vehicle_id: "aito_m9_2024_erev_max", name: "问界 M9", spec: "鸿蒙智行 6座旗舰", price: "46.98万" },
  { vehicle_id: "geely_galaxy_e5_2024_530_tansuo_plus", name: "吉利 银河E5", spec: "530km 紧凑SUV", price: "13.58万" },
];

// 只在目标图解码后更新展台，快速连点时以最后一次选择为准。
const photos = ref(showroomSpotlights.map(() => ({ ready: false, failed: false, attempt: 0 })));
const spotlightIdx = ref(0);
const previousIdx = ref(-1);
const requestedIdx = ref(0);
const progressKey = ref(0);
const pauseHero = ref(false);
const activeSpotlight = computed(() => showroomSpotlights[spotlightIdx.value]);

function selectSpotlight(idx: number) {
  requestedIdx.value = idx;
  const photo = photos.value[idx];
  if (photo.failed) {
    photo.failed = false;
    photo.attempt++;
  }
  if (!photo.ready) return;
  if (idx !== spotlightIdx.value) {
    previousIdx.value = photos.value[spotlightIdx.value].ready ? spotlightIdx.value : -1;
    spotlightIdx.value = idx;
  }
  progressKey.value++;
}

async function photoLoaded(idx: number, event: Event) {
  const image = event.currentTarget as HTMLImageElement;
  try {
    await image.decode();
  } catch {
    if (image.isConnected) photoFailed(idx);
    return;
  }
  if (!image.isConnected) return;
  photos.value[idx].ready = true;
  if (requestedIdx.value === idx) selectSpotlight(idx);
}

function photoFailed(idx: number) {
  photos.value[idx].failed = true;
  if (requestedIdx.value === idx) requestedIdx.value = spotlightIdx.value;
}

// 进度条是唯一的轮播时钟，悬停暂停、手动切换及自动前进保持同步。
function advanceSpotlight() {
  for (let offset = 1; offset < photos.value.length; offset++) {
    const next = (spotlightIdx.value + offset) % photos.value.length;
    if (photos.value[next].ready) return selectSpotlight(next);
  }
  progressKey.value++;
}

function openSpotlightVehicle(car: (typeof showroomSpotlights)[number]) {
  router.push({ path: "/vehicles", query: { detail: car.vehicle_id } });
}

const quickDemands = [
  { label: "15万家用大空间+家充", prompt: "我预算15万元，每天上下班通勤60公里，家里有充电桩，偶尔跑高速，希望空间大一点，帮我推荐三款车，并计算五年用车成本。" },
  { label: "12万高性价比纯电/插混", prompt: "我预算12万元以内，平时市区通勤为主，家里有充电桩，希望空间实用且省钱，推荐三款车。" },
  { label: "25万科技家庭SUV对比", prompt: "请帮我对比特斯拉 Model Y 后轮驱动版、理想 L6 Pro 和小米 SU7 标准版，给出参数和五年用车成本分析。" },
  { label: "必须带直流快充与L2", prompt: "预算14万以内买一辆大空间紧凑型或中型SUV，必须支持直流快充并且配备L2级辅助驾驶和前排座椅通风，请核查具体配置版本后推荐。" },
];

const hotQuestions = [
  {
    tag: "多工具综合推荐",
    title: "15万通勤+五年成本",
    text: "我预算15万元，每天上下班通勤60公里，家里有充电桩，偶尔跑高速，希望空间大一点，帮我推荐三款车，并计算五年用车成本。",
  },
  {
    tag: "配置核验排除",
    title: "直流快充+座椅通风",
    text: "预算14万以内想买大空间新能源SUV，必须支持直流快充、L2辅助驾驶和前排座椅通风，宋PLUS DM-i 75KM豪华型和银河E5 440km启航版能满足吗？如果不满足请推荐替代车。",
  },
  {
    tag: "精确成本计算",
    title: "年度燃油费测算",
    text: "每年行驶20000公里，百公里油耗7升，油价8元，每年燃油费用是多少？",
  },
  {
    tag: "边界条件验证",
    title: "超约束异常提示",
    text: "预算5万元，购买一辆全新七座纯电SUV，续航超过800公里，请推荐。",
  },
];

function launchChat(text?: string) {
  const q = (text ?? query.value).trim();
  if (!q) {
    router.push("/chat");
    return;
  }
  store.pendingPrompt = q;
  router.push({ path: "/chat", query: { new: String(Date.now()) } });
}

function jumpCategory(sel: CategorySelection) {
  const q: Record<string, string> = {};
  if (sel.body_type) q.body_type = sel.body_type;
  if (sel.segment) q.segment = sel.segment;
  if (sel.powertrain_type) q.powertrain_type = sel.powertrain_type;
  router.push({ path: "/vehicles", query: q });
}

onMounted(async () => {
  store.refreshKbStatus();
  store.refreshHistory();
  tickTypewriter();
  try {
    const res = await api.getVehicles({ page: 1, page_size: 8, sort_by: "wheelbase_desc" });
    featured.value = res.items || [];
  } catch {
    featured.value = [];
  }
});

onBeforeUnmount(() => {
  if (typeTimer) clearTimeout(typeTimer);
});
</script>

<style scoped>
/* 旗舰动态汽车展厅 Hero */
.showroom-hero {
  position: relative;
  overflow: hidden;
  border-radius: var(--am-radius-lg);
  background: linear-gradient(135deg, #090e1b 0%, #101828 54%, #0d1526 100%);
  border: 1px solid rgba(255, 255, 255, 0.11);
  box-shadow: var(--am-shadow-hero);
  padding: 28px 30px 26px;
  margin-bottom: 14px;
  display: grid;
  grid-template-columns: 1.24fr 0.96fr;
  gap: 28px;
  align-items: center;
  animation: amRiseIn 0.45s cubic-bezier(0.22, 1, 0.36, 1) both;
}
.sh-left,
.sh-right {
  position: relative;
  z-index: 1;
  min-width: 0;
}
.sh-top-badges {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}
.sh-eyebrow {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 11.5px;
  font-weight: 600;
  color: #dbeafe;
  background: rgba(59, 130, 246, 0.2);
  border: 1px solid rgba(147, 197, 253, 0.28);
  padding: 4px 12px;
  border-radius: 999px;
}
.sh-live-pill {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 11.5px;
  font-weight: 600;
  color: #a7f3d0;
  background: rgba(16, 185, 129, 0.14);
  border: 1px solid rgba(52, 211, 153, 0.26);
  padding: 4px 10px;
  border-radius: 999px;
}
.sh-live-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: #34d399;
  box-shadow: 0 0 8px #34d399;
  animation: amPulseDot 2.2s ease-in-out infinite;
}
.sh-title {
  margin: 14px 0 8px;
  font-size: 32px;
  font-weight: 800;
  letter-spacing: -0.025em;
  color: #ffffff;
  display: flex;
  align-items: baseline;
  gap: 10px;
  flex-wrap: wrap;
}
.sh-title-en {
  font-size: 17px;
  font-weight: 500;
  letter-spacing: 0.06em;
  color: #94a3b8;
}
.sh-desc {
  margin: 0 0 18px;
  font-size: 13.8px;
  line-height: 1.65;
  color: #cbd5e1;
  max-width: 620px;
}

.sh-composer {
  background: rgba(15, 23, 42, 0.72);
  border: 1px solid rgba(148, 163, 184, 0.26);
  border-radius: 15px;
  padding: 12px 14px 11px;
  box-shadow: 0 16px 36px rgba(0, 0, 0, 0.34);
  transition: box-shadow 0.22s ease, border-color 0.22s ease;
}
.sh-composer:focus-within {
  border-color: var(--am-primary);
  box-shadow: 0 18px 40px rgba(0, 0, 0, 0.42), 0 0 0 3px var(--am-accent-glow);
}
.sh-composer :deep(.el-textarea__inner) {
  border: none;
  box-shadow: none;
  background: transparent;
  padding: 3px 4px;
  font-size: 14px;
  color: #f8fafc;
}
.sh-composer :deep(.el-textarea__inner::placeholder) {
  color: #94a3b8;
}
.sh-composer-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  margin-top: 8px;
  padding-top: 9px;
  border-top: 1px solid rgba(148, 163, 184, 0.16);
}
.sh-composer-hint {
  font-size: 11.5px;
  color: #94a3b8;
}
.sh-send-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  border: none;
  border-radius: 10px;
  padding: 8px 16px;
  background: linear-gradient(135deg, var(--am-primary) 0%, var(--am-accent) 100%);
  color: #ffffff;
  font-size: 13px;
  font-weight: 650;
  cursor: pointer;
  transition: transform 0.16s ease, box-shadow 0.16s ease;
  flex-shrink: 0;
}
.sh-send-btn:hover {
  transform: translateY(-1px) scale(1.015);
  box-shadow: 0 10px 24px var(--am-accent-glow);
}

.sh-chips {
  display: flex;
  flex-wrap: wrap;
  gap: 7px;
  margin-top: 13px;
}
.sh-chip {
  border: 1px solid rgba(255, 255, 255, 0.14);
  background: rgba(255, 255, 255, 0.06);
  color: #e2e8f0;
  font-size: 12px;
  padding: 5px 11px;
  border-radius: 999px;
  cursor: pointer;
  transition: all 0.18s ease;
}
.sh-chip:hover {
  transform: translateY(-1px);
  background: var(--am-primary-soft);
  border-color: var(--am-primary);
  color: #ffffff;
}

/* 右侧电影级实车展台 */
.sh-stage {
  position: relative;
  border-radius: 16px;
  overflow: hidden;
  aspect-ratio: 16 / 10;
  cursor: pointer;
  border: 1px solid rgba(255, 255, 255, 0.14);
  background: #0b1120;
}
.sh-photos {
  position: absolute;
  inset: 0;
  isolation: isolate;
  background: linear-gradient(135deg, var(--am-surface-solid), var(--am-primary-soft));
}
.sh-photo-status {
  position: absolute;
  inset: 0;
  display: grid;
  place-items: center;
  color: var(--am-ink);
  font-size: 14px;
}
.sh-stage-img {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
  opacity: 0;
}
.sh-stage-img.current, .sh-stage-img.previous {
  opacity: 1;
  animation: amKenBurns 6.4s ease-out forwards;
}
.sh-stage-img.previous {
  animation-play-state: paused;
}
.sh-stage-img.current {
  z-index: 1;
}
/* 连点时立即取消上一张的淡入，保证底图始终不透明。 */
@keyframes shReveal {
  from { opacity: 0; }
  to { opacity: 1; }
}
@media (prefers-reduced-motion: no-preference) {
  .sh-photos.crossfade .sh-stage-img.current {
    animation: amKenBurns 6.4s ease-out forwards, shReveal .2s ease-out;
  }
}
@media (prefers-reduced-motion: reduce) {
  .sh-stage-img.current, .sh-stage-img.previous { animation: none; }
}
.sh-stage-vignette {
  position: absolute;
  inset: 0;
  background: linear-gradient(
    180deg,
    rgba(9, 14, 26, 0.36) 0%,
    rgba(9, 14, 26, 0.05) 38%,
    rgba(9, 14, 26, 0.88) 100%
  );
  pointer-events: none;
}
.sh-stage-top {
  position: absolute;
  top: 12px;
  left: 14px;
  right: 14px;
  display: flex;
  align-items: center;
  justify-content: space-between;
}
.sh-stage-tag {
  font-size: 11px;
  font-weight: 600;
  color: #f8fafc;
  background: rgba(15, 23, 42, 0.65);
  border: 1px solid rgba(255, 255, 255, 0.18);
  padding: 3px 10px;
  border-radius: 999px;
}
.sh-stage-index {
  font-size: 11px;
  font-weight: 600;
  color: rgba(255, 255, 255, 0.8);
  letter-spacing: 0.06em;
}
.sh-stage-bottom {
  position: absolute;
  left: 16px;
  right: 16px;
  bottom: 14px;
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 12px;
}
.sh-stage-brand {
  font-size: 20px;
  font-weight: 750;
  color: #ffffff;
  letter-spacing: -0.01em;
}
.sh-stage-spec {
  font-size: 12px;
  color: #cbd5e1;
  margin-top: 2px;
}
.sh-stage-cta {
  text-align: right;
  flex-shrink: 0;
}
.sh-stage-price {
  font-size: 21px;
  font-weight: 800;
  color: #ffffff;
  line-height: 1.1;
}
.sh-stage-price span {
  font-size: 12px;
  font-weight: 500;
  color: #93c5fd;
  margin-left: 2px;
}
.sh-stage-link {
  display: inline-flex;
  align-items: center;
  gap: 2px;
  font-size: 11.5px;
  font-weight: 600;
  color: #93c5fd;
  margin-top: 3px;
}

.sh-stage-dots {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 8px;
  margin-top: 10px;
}
.sh-stage-tab {
  border: none;
  background: transparent;
  padding: 4px 2px;
  text-align: left;
  cursor: pointer;
}
.sh-tab-track {
  position: relative;
  display: block;
  height: 3px;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.16);
  margin-bottom: 5px;
  overflow: hidden;
}
@keyframes shProgressFill {
  from { transform: scaleX(0); }
  to { transform: scaleX(1); }
}
.sh-tab-fill {
  position: absolute;
  inset: 0;
  background: linear-gradient(90deg, var(--am-primary), var(--am-accent));
  transform-origin: left center;
  animation: shProgressFill 6s linear forwards;
}
.sh-stage-tab.paused .sh-tab-fill {
  animation-play-state: paused;
}
.sh-tab-name {
  display: block;
  font-size: 11.5px;
  font-weight: 550;
  color: #94a3b8;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  transition: color 0.15s;
}
.sh-stage-tab.active .sh-tab-name,
.sh-stage-tab:hover .sh-tab-name {
  color: #f8fafc;
}

/* 动态滚动展车快讯带 */
.sh-ticker {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 8px 14px;
  margin-bottom: 16px;
  overflow: hidden;
}
.sh-ticker-badge {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 4px 10px;
  border-radius: 999px;
  background: var(--am-primary-soft);
  color: var(--am-primary);
  font-size: 11.5px;
  font-weight: 700;
  flex-shrink: 0;
}
.sh-ticker-viewport {
  flex: 1;
  overflow: hidden;
  mask-image: linear-gradient(90deg, transparent, #000 3%, #000 97%, transparent);
}
.sh-ticker-track {
  display: flex;
  align-items: center;
  gap: 10px;
  width: max-content;
  animation: amTickerScroll 34s linear infinite;
}
.sh-ticker:hover .sh-ticker-track {
  animation-play-state: paused;
}
.sh-ticker-pill {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  padding: 5px 12px;
  border-radius: 999px;
  border: 1px solid var(--am-border);
  background: var(--am-surface-soft);
  color: var(--am-ink);
  font-size: 12px;
  cursor: pointer;
  white-space: nowrap;
  transition: border-color 0.15s, background 0.15s, transform 0.15s;
}
.sh-ticker-pill:hover {
  border-color: var(--am-primary);
  background: var(--am-primary-soft);
  transform: translateY(-1px);
}
.tk-name {
  font-weight: 650;
}
.tk-spec {
  color: var(--am-ink-muted);
  font-size: 11.5px;
}
.tk-price {
  color: var(--am-primary);
  font-weight: 700;
}

/* 热门问题 + 最近对话 */
.two-col {
  display: grid;
  grid-template-columns: 1.55fr 1fr;
  gap: 16px;
  margin-bottom: 26px;
}
.panel {
  padding: 18px 20px;
}
.panel-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 14px;
}
.panel-title {
  display: flex;
  align-items: center;
  gap: 9px;
  font-size: 15px;
  font-weight: 700;
  color: var(--am-ink);
}
.panel-icon {
  width: 28px;
  height: 28px;
  border-radius: 8px;
  display: flex;
  align-items: center;
  justify-content: center;
}
.panel-icon.blue {
  background: var(--am-primary-soft);
  color: var(--am-primary);
}
.panel-icon.slate {
  background: var(--am-surface-muted);
  color: var(--am-ink-secondary);
}
.panel-note {
  font-size: 12px;
  color: var(--am-ink-muted);
}
.hot-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.hot-item {
  display: flex;
  align-items: center;
  gap: 10px;
  width: 100%;
  text-align: left;
  padding: 11px 13px;
  border: 1px solid var(--am-border);
  border-radius: 11px;
  background: var(--am-surface-soft);
  cursor: pointer;
  transition: border-color 0.15s, background 0.15s, transform 0.15s;
}
.hot-item:hover {
  border-color: var(--am-primary);
  background: var(--am-surface-solid);
  transform: translateX(3px);
}
.hot-tag {
  font-size: 11px;
  font-weight: 600;
  color: var(--am-primary);
  background: var(--am-primary-soft);
  padding: 2px 8px;
  border-radius: 6px;
  flex-shrink: 0;
}
.hot-text {
  flex: 1;
  font-size: 13px;
  color: var(--am-ink);
  line-height: 1.48;
}
.hot-arrow {
  color: var(--am-ink-muted);
  flex-shrink: 0;
  transition: transform 0.15s ease;
}
.hot-item:hover .hot-arrow {
  transform: translateX(3px);
  color: var(--am-primary);
}

.history-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.history-item {
  padding: 10px 13px;
  border-radius: 10px;
  border: 1px solid var(--am-border);
  background: var(--am-surface-soft);
  cursor: pointer;
  transition: border-color 0.15s, background 0.15s, transform 0.15s;
}
.history-item:hover {
  border-color: var(--am-primary);
  background: var(--am-surface-solid);
  transform: translateX(2px);
}
.history-title {
  font-size: 13.5px;
  font-weight: 600;
  color: var(--am-ink);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.history-meta {
  font-size: 11.5px;
  color: var(--am-ink-muted);
  margin-top: 3px;
}
.empty-hint {
  font-size: 13px;
  color: var(--am-ink-muted);
  padding: 24px 0;
  text-align: center;
}

.sec-head {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  margin-bottom: 14px;
  gap: 12px;
}
.sec-title {
  margin: 0;
  font-size: 19px;
  font-weight: 750;
  letter-spacing: -0.015em;
}
.sec-sub {
  margin: 3px 0 0;
  font-size: 12.5px;
  color: var(--am-ink-muted);
}
.vehicle-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(275px, 1fr));
  gap: 18px;
}

@media (max-width: 1180px) {
  .showroom-hero {
    grid-template-columns: 1fr;
  }
  .vehicle-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .two-col {
    grid-template-columns: 1fr;
  }
}
</style>
