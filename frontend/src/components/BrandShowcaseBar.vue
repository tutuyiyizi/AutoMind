<template>
  <section class="brand-wall am-card">
    <div class="bw-head">
      <div class="bw-title-wrap">
        <span class="bw-eyebrow">BRANDS</span>
        <span class="bw-title">热门品牌快捷选车</span>
        <span class="bw-sub">直达真实车型库精准筛选</span>
      </div>
      <button type="button" class="bw-all-btn" @click="$emit('all')">
        全部 25 个品牌 <ChevronRight :size="14" />
      </button>
    </div>

    <div class="bw-grid">
      <button
        v-for="b in showcaseBrands"
        :key="b.name"
        type="button"
        class="bw-item"
        @click="$emit('select', b.name)"
      >
        <div class="bw-emblem" aria-hidden="true">
          <img :src="b.logo" :class="b.size" alt="" draggable="false" />
        </div>
        <div class="bw-info">
          <div class="bw-name">{{ b.name }}</div>
          <div class="bw-meta tabular-nums">{{ b.tag }}</div>
        </div>
      </button>
    </div>
  </section>
</template>

<script setup lang="ts">
import { ChevronRight } from "lucide-vue-next";
import byd from "@/assets/brands/byd-logo.svg";
import xiaomi from "@/assets/brands/xiaomi-logo.svg";
import tesla from "@/assets/brands/tesla-logo.svg";
import liAuto from "@/assets/brands/li-auto-logo.svg";
import xpeng from "@/assets/brands/xpeng-logo.png";
import aito from "@/assets/brands/aito-logo.svg";
import zeekr from "@/assets/brands/zeekr-logo.png";
import nio from "@/assets/brands/nio-logo.png";
import mercedesBenz from "@/assets/brands/mercedes-benz-logo.svg";
import bmw from "@/assets/brands/bmw-logo.svg";
import audi from "@/assets/brands/audi-logo.svg";
import porsche from "@/assets/brands/porsche-logo.svg";
import volkswagen from "@/assets/brands/volkswagen-logo.svg";
import toyota from "@/assets/brands/toyota-logo.svg";

defineEmits<{
  (e: "select", brand: string): void;
  (e: "all"): void;
}>();

const showcaseBrands = [
  { name: "比亚迪", logo: byd, size: "wide", tag: "15 款 · 新能源" },
  { name: "小米", logo: xiaomi, tag: "5 款 · 性能科技" },
  { name: "特斯拉", logo: tesla, tag: "5 款 · 纯电标杆" },
  { name: "理想", logo: liAuto, tag: "4 款 · 家庭旗舰" },
  { name: "小鹏", logo: xpeng, tag: "6 款 · 高阶智驾" },
  { name: "问界", logo: aito, size: "tall", tag: "2 款 · 鸿蒙智行" },
  { name: "极氪", logo: zeekr, size: "small", tag: "3 款 · 豪华猎装" },
  { name: "蔚来", logo: nio, tag: "2 款 · 换电豪华" },
  { name: "奔驰", logo: mercedesBenz, tag: "5 款 · 德系豪华" },
  { name: "宝马", logo: bmw, tag: "5 款 · 操控典范" },
  { name: "奥迪", logo: audi, size: "wide", tag: "5 款 · 科技豪华" },
  { name: "保时捷", logo: porsche, size: "crest", tag: "2 款 · 性能图腾" },
  { name: "大众", logo: volkswagen, tag: "8 款 · 德系品质" },
  { name: "丰田", logo: toyota, tag: "6 款 · 双擎省心" },
];
</script>

<style scoped>
.brand-wall {
  padding: 15px 18px 16px;
  margin-bottom: 22px;
  background: var(--am-surface);
}
.bw-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 12px;
}
.bw-title-wrap {
  display: flex;
  align-items: center;
  gap: 9px;
  flex-wrap: wrap;
}
.bw-eyebrow {
  font-size: 10px;
  font-weight: 750;
  letter-spacing: 0.12em;
  color: #ffffff;
  background: linear-gradient(135deg, #1d4ed8 0%, #2563eb 100%);
  padding: 2px 7px;
  border-radius: 5px;
}
.bw-title {
  font-size: 14.5px;
  font-weight: 700;
  color: var(--am-ink);
}
.bw-sub {
  font-size: 12px;
  color: var(--am-ink-muted);
}
.bw-all-btn {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  border: none;
  background: transparent;
  color: var(--am-primary);
  font-size: 12.5px;
  font-weight: 600;
  cursor: pointer;
  padding: 4px 8px;
  border-radius: 7px;
  transition: background 0.15s;
}
.bw-all-btn:hover {
  background: var(--am-primary-soft);
}
.bw-grid {
  display: grid;
  grid-template-columns: repeat(7, minmax(0, 1fr));
  gap: 8px;
}
.bw-item {
  display: flex;
  align-items: center;
  gap: 9px;
  padding: 9px 10px;
  border-radius: 10px;
  border: 1px solid var(--am-border);
  background: var(--am-surface-soft);
  text-align: left;
  cursor: pointer;
  transition: transform 0.18s ease, border-color 0.18s ease, background 0.18s ease, box-shadow 0.18s ease;
}
.bw-item:hover {
  transform: translateY(-2px);
  border-color: rgba(59, 130, 246, 0.55);
  background: var(--am-surface-solid);
  box-shadow: var(--am-shadow-sm);
}
.bw-emblem {
  width: 34px;
  height: 34px;
  flex-shrink: 0;
  display: grid;
  place-items: center;
  border-radius: 9px;
  overflow: hidden;
  background: linear-gradient(145deg, #fff, #e6edf6);
  box-shadow: inset 0 1px 0 #ffffffae, 0 1px 3px #06132426;
  color-scheme: light;
}
.bw-emblem img {
  width: 24px;
  height: 24px;
  object-fit: contain;
  mix-blend-mode: multiply;
}
.bw-emblem img.wide { width: 29px; }
.bw-emblem img.tall { width: 32px; height: 32px; }
.bw-emblem img.crest { width: 29px; height: 29px; }
.bw-emblem img.small { width: 20px; height: 20px; }
.bw-info {
  min-width: 0;
  flex: 1;
}
.bw-name {
  font-size: 13px;
  font-weight: 650;
  color: var(--am-ink);
  line-height: 1.25;
}
.bw-meta {
  font-size: 10.5px;
  color: var(--am-ink-muted);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  margin-top: 2px;
}
@media (max-width: 1280px) {
  .bw-grid {
    grid-template-columns: repeat(5, minmax(0, 1fr));
  }
}
@media (max-width: 900px) {
  .bw-grid {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
}
</style>
