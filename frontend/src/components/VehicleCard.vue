<template>
  <div
    class="vc-card am-card"
    :class="{ compact }"
  >
    <div class="vc-media" @click="$emit('detail', vehicle)">
      <img
        :src="currentPhoto.url || '/static/images/placeholder.svg'"
        :alt="`${vehicle.brand} ${vehicle.series}`"
        loading="lazy"
      />
      <div class="vc-vignette" aria-hidden="true"></div>
      <span class="vc-badge" :class="powertrainTone">{{ vehicle.powertrain_type }}</span>
      <span class="vc-year">{{ vehicle.year }}款</span>
      <template v-if="gallery.length > 1">
        <button
          class="vc-nav vc-prev"
          type="button"
          title="上一张实拍图"
          @click.stop="stepPhoto(-1)"
        >
          <ChevronLeft :size="15" />
        </button>
        <button
          class="vc-nav vc-next"
          type="button"
          title="下一张实拍图"
          @click.stop="stepPhoto(1)"
        >
          <ChevronRight :size="15" />
        </button>
        <span class="vc-photo-count tabular-nums">
          {{ photoIdx + 1 }}/{{ gallery.length }}
        </span>
        <div class="vc-dots" @click.stop>
          <button
            v-for="(g, i) in gallery"
            :key="g.url"
            type="button"
            class="vc-dot"
            :class="{ active: i === photoIdx }"
            :title="g.label || `图 ${i + 1}`"
            @click.stop="photoIdx = i"
          />
        </div>
      </template>
    </div>

    <div class="vc-body">
      <div class="vc-top">
        <div>
          <div class="vc-title" @click="$emit('detail', vehicle)">
            {{ vehicle.brand }} {{ vehicle.series }}
          </div>
          <div class="vc-trim" :title="vehicle.trim">{{ vehicle.trim }}</div>
        </div>
        <div class="vc-price tabular-nums">
          <span class="vc-price-num">{{ Number(vehicle.msrp_wan).toFixed(2) }}</span>
          <span class="vc-price-unit">万</span>
          <div class="vc-price-type">{{ vehicle.price_type || "官方指导价" }}</div>
        </div>
      </div>

      <div class="vc-specs tabular-nums">
        <div class="vc-spec-item">
          <span class="k">级别/座位</span>
          <span class="v">{{ vehicle.segment }} · {{ vehicle.seats }}座</span>
        </div>
        <div class="vc-spec-item">
          <span class="k">轴距</span>
          <span class="v">{{ vehicle.wheelbase_mm ? `${vehicle.wheelbase_mm}mm` : "暂无资料" }}</span>
        </div>
        <div class="vc-spec-item">
          <span class="k">纯电续航</span>
          <span class="v">
            {{
              vehicle.range_km
                ? `${Math.round(vehicle.range_km)}km (${vehicle.range_standard || ""})`
                : vehicle.comprehensive_range_km
                  ? `综合${Math.round(vehicle.comprehensive_range_km)}km`
                  : "非插电"
            }}
          </span>
        </div>
        <div class="vc-spec-item">
          <span class="k">快充能力</span>
          <span class="v">{{ vehicle.fast_charge_supported ? "支持直流快充" : "不支持快充" }}</span>
        </div>
      </div>

      <div v-if="!compact && vehicle.highlights?.length" class="vc-tags">
        <span v-for="h in vehicle.highlights.slice(0, 3)" :key="h" class="vc-tag">{{ h }}</span>
      </div>

      <div class="vc-actions">
        <el-button size="small" plain @click="$emit('detail', vehicle)">详情</el-button>
        <el-button
          size="small"
          :type="isCompared ? 'primary' : 'default'"
          @click="store.toggleCompare(vehicle.vehicle_id)"
        >
          <GitCompareArrows :size="13" style="margin-right: 4px" />
          {{ isCompared ? "已加入对比" : "对比" }}
        </el-button>
        <el-button
          size="small"
          :type="isFavorited ? 'warning' : 'default'"
          plain
          class="vc-fav-btn"
          :class="{ popped: favPopped }"
          @click="handleFavClick"
        >
          <Heart :size="13" :fill="isFavorited ? 'currentColor' : 'none'" />
        </el-button>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { ChevronLeft, ChevronRight, GitCompareArrows, Heart } from "lucide-vue-next";
import { useAppStore } from "@/stores/appStore";

const props = defineProps<{ vehicle: any; compact?: boolean }>();
defineEmits<{ (e: "detail", vehicle: any): void }>();

const store = useAppStore();
const favPopped = ref(false);

function handleFavClick() {
  favPopped.value = false;
  requestAnimationFrame(() => {
    favPopped.value = true;
    setTimeout(() => (favPopped.value = false), 420);
  });
  store.toggleFavorite(props.vehicle.vehicle_id);
}

const isCompared = computed(() => store.compareIds.includes(props.vehicle.vehicle_id));
const isFavorited = computed(() => store.favoriteIds.includes(props.vehicle.vehicle_id));
const powertrainTone = computed(() => {
  const pt = String(props.vehicle?.powertrain_type || "");
  if (pt === "纯电") return "ev";
  if (pt === "插电混动" || pt === "增程") return "phev";
  return "ice";
});

const photoIdx = ref(0);
const gallery = computed<Array<{ url: string; label?: string; attribution?: string }>>(() => {
  const g = props.vehicle?.gallery;
  if (Array.isArray(g) && g.length) return g;
  return props.vehicle?.image_url ? [{ url: props.vehicle.image_url, label: "主图" }] : [];
});
const currentPhoto = computed(() => gallery.value[photoIdx.value] || { url: props.vehicle?.image_url || "" });

watch(
  () => props.vehicle?.vehicle_id,
  () => {
    photoIdx.value = 0;
  }
);

function stepPhoto(delta: number) {
  const n = gallery.value.length;
  if (n <= 1) return;
  photoIdx.value = (photoIdx.value + delta + n) % n;
}
</script>

<style scoped>
.vc-card {
  position: relative;
  overflow: hidden;
  display: flex;
  flex-direction: column;
  border-radius: 15px;
  border: 1px solid var(--am-border);
  box-shadow: var(--am-shadow-xs);
  animation: amRiseIn 0.38s cubic-bezier(0.22, 1, 0.36, 1) both;
  transition: transform 0.24s cubic-bezier(0.22, 1, 0.36, 1),
    box-shadow 0.24s ease,
    border-color 0.24s ease;
}
.vc-media,
.vc-body {
  position: relative;
  z-index: 1;
}
.vc-fav-btn.popped svg {
  animation: amHeartPop 0.38s ease;
}
.vc-card:hover {
  transform: translateY(-4px);
  border-color: rgba(59, 130, 246, 0.45);
  box-shadow: var(--am-shadow-md);
}
.vc-media {
  position: relative;
  aspect-ratio: 16 / 10;
  background: #0f172a;
  cursor: pointer;
  overflow: hidden;
}
.vc-media img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
  transition: transform 0.48s cubic-bezier(0.22, 1, 0.36, 1);
}
.vc-card:hover .vc-media img {
  transform: scale(1.045);
}
.vc-vignette {
  position: absolute;
  inset: 0;
  background: linear-gradient(
    180deg,
    rgba(11, 17, 32, 0.16) 0%,
    transparent 35%,
    transparent 62%,
    rgba(11, 17, 32, 0.52) 100%
  );
  pointer-events: none;
  z-index: 1;
}
.vc-nav {
  position: absolute;
  top: 50%;
  transform: translateY(-50%);
  width: 28px;
  height: 28px;
  border-radius: 50%;
  border: 1px solid rgba(255, 255, 255, 0.22);
  background: rgba(11, 17, 32, 0.62);
  color: #ffffff;
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  opacity: 0;
  transition: opacity 0.18s ease, background 0.18s ease;
  z-index: 3;
}
.vc-media:hover .vc-nav {
  opacity: 1;
}
.vc-nav:hover {
  background: rgba(29, 78, 216, 0.92);
}
.vc-prev {
  left: 9px;
}
.vc-next {
  right: 9px;
}
.vc-photo-count {
  position: absolute;
  right: 10px;
  bottom: 9px;
  z-index: 2;
  background: rgba(11, 17, 32, 0.7);
  color: #ffffff;
  font-size: 10.5px;
  font-weight: 600;
  padding: 2px 8px;
  border-radius: 999px;
}
.vc-dots {
  position: absolute;
  left: 50%;
  bottom: 9px;
  z-index: 2;
  transform: translateX(-50%);
  display: flex;
  align-items: center;
  gap: 5px;
  background: rgba(11, 17, 32, 0.48);
  padding: 4px 8px;
  border-radius: 999px;
}
.vc-dot {
  width: 5.5px;
  height: 5.5px;
  border-radius: 50%;
  border: none;
  padding: 0;
  background: rgba(255, 255, 255, 0.5);
  cursor: pointer;
  transition: transform 0.15s, background 0.15s;
}
.vc-dot.active {
  background: #ffffff;
  transform: scale(1.3);
}
.vc-badge {
  position: absolute;
  left: 10px;
  top: 10px;
  z-index: 2;
  color: #fff;
  font-size: 11px;
  font-weight: 650;
  padding: 3px 9px;
  border-radius: 7px;
  border: 1px solid rgba(255, 255, 255, 0.16);
}
.vc-badge.ev {
  background: rgba(29, 78, 216, 0.84);
}
.vc-badge.phev {
  background: rgba(5, 150, 105, 0.86);
}
.vc-badge.ice {
  background: rgba(15, 23, 42, 0.8);
}
.vc-year {
  position: absolute;
  right: 10px;
  top: 10px;
  z-index: 2;
  background: rgba(11, 17, 32, 0.72);
  border: 1px solid rgba(255, 255, 255, 0.18);
  color: #f8fafc;
  font-size: 11px;
  font-weight: 650;
  padding: 3px 8px;
  border-radius: 7px;
}
.vc-body {
  padding: 15px 15px 14px;
  display: flex;
  flex-direction: column;
  gap: 11px;
  flex: 1;
}
.vc-top {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 10px;
}
.vc-top > div:first-child {
  min-width: 0;
  flex: 1;
}
.vc-title {
  font-size: 16px;
  font-weight: 750;
  letter-spacing: -0.015em;
  color: var(--am-ink);
  cursor: pointer;
}
.vc-title:hover {
  color: var(--am-primary);
}
.vc-trim {
  font-size: 12px;
  color: var(--am-ink-muted);
  margin-top: 3px;
  max-width: 210px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.vc-price {
  text-align: right;
  flex-shrink: 0;
}
.vc-price-num {
  font-size: 20px;
  font-weight: 800;
  letter-spacing: -0.02em;
  color: var(--am-ink);
}
.vc-price-unit {
  font-size: 12px;
  font-weight: 600;
  color: var(--am-primary);
  margin-left: 2px;
}
.vc-price-type {
  font-size: 10.5px;
  color: var(--am-ink-muted);
}
.vc-specs {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 7px 12px;
  background: var(--am-surface-soft);
  border: 1px solid var(--am-border);
  border-radius: 10px;
  padding: 9px 11px;
}
.vc-spec-item {
  display: flex;
  flex-direction: column;
}
.vc-spec-item .k {
  font-size: 11px;
  color: var(--am-ink-muted);
}
.vc-spec-item .v {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--am-ink);
}
.vc-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
}
.vc-tag {
  font-size: 11px;
  color: var(--am-ink-secondary);
  background: var(--am-surface-muted);
  padding: 2px 7px;
  border-radius: 5px;
}
.vc-actions {
  margin-top: auto;
  display: flex;
  gap: 6px;
}
.vc-actions .el-button {
  flex: 1;
}
.vc-actions .el-button:last-child {
  flex: 0 0 auto;
}
</style>
