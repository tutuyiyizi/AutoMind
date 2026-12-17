<template>
  <div class="am-atmosphere" aria-hidden="true">
    <div ref="landscape" class="am-landscape"></div>
    <div ref="aurora" class="am-aurora">
      <canvas ref="ribbon" width="768" height="256"></canvas>
    </div>
  </div>
</template>

<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, watch } from "vue";
import { useAppStore } from "@/stores/appStore";

const store = useAppStore();
const landscape = ref<HTMLDivElement>();
const aurora = ref<HTMLDivElement>();
const ribbon = ref<HTMLCanvasElement>();
const motion = matchMedia("(prefers-reduced-motion: no-preference) and (any-pointer: fine)");
const events = new AbortController();
const cardSelector = ".am-card, .showroom-hero, .cw-card, .bw-item, .hot-item, .history-item, .sh-stage";

// 只在挂载和换肤时绘制。两条不同颜色的光带在同一张小画布上合成。
function drawSky() {
  const canvas = ribbon.value;
  const ctx = canvas?.getContext("2d");
  if (!canvas || !ctx) return;
  const style = getComputedStyle(canvas);
  const sky = style.getPropertyValue("--sky-glow").trim();
  const accent = style.getPropertyValue("--am-accent").trim();
  const { width, height } = canvas;
  ctx.clearRect(0, 0, width, height);
  for (let x = 0; x < width; x++) {
    const phase = x / width * Math.PI * 2;
    const ridge = 135 + Math.sin(phase * 1.55 + .6) * 38 + Math.cos(phase * 2) * 15;
    const glow = ctx.createLinearGradient(0, ridge - 80, 0, ridge + 28);
    glow.addColorStop(0, sky + "00");
    glow.addColorStop(.42, sky + "36");
    glow.addColorStop(.71, sky + "77");
    glow.addColorStop(.76, sky + "93");
    glow.addColorStop(1, sky + "00");
    ctx.fillStyle = glow;
    ctx.fillRect(x, 0, 1, height);
    const y = 147 + Math.cos(phase * 1.7 - 1) * 50;
    const light = ctx.createLinearGradient(0, y - 65, 0, y + 25);
    light.addColorStop(0, accent + "00");
    light.addColorStop(.68, accent + "5a");
    light.addColorStop(1, accent + "00");
    ctx.fillStyle = light;
    ctx.fillRect(x, 0, 1, height);
  }
}

const rim = document.createElement("span");
rim.className = "am-rim";
rim.setAttribute("aria-hidden", "true");
const strips = Array.from({ length: 4 }, () => document.createElement("i"));
rim.append(...strips);
let frame = 0;
let scrollTimer = 0;
let pointer: PointerEvent | null = null;

function paint() {
  frame = 0;
  if (!pointer || !landscape.value || !aurora.value) return;
  const { clientX: x, clientY: y, target } = pointer;
  const card = target instanceof Element && target.closest(".am-content")
    ? target.closest<HTMLElement>(cardSelector) : null;
  const box = card?.getBoundingClientRect();
  const px = innerWidth / 2 - x;
  const py = innerHeight / 2 - y;
  landscape.value.style.transform = `translate3d(${Math.round(px * .02)}px, ${Math.round(py * .02)}px, 0)`;
  aurora.value.style.transform = `translate3d(${Math.round(px * .05)}px, ${Math.round(py * .05)}px, 0)`;

  if (!card || !box || x < box.left || x > box.right || y < box.top || y > box.bottom) {
    rim.remove();
    return;
  }
  if (rim.parentElement !== card) card.append(rim);
  const dx = Math.round(x - box.left);
  const dy = Math.round(y - box.top);
  const distances = [dy, box.height - dy, dx, box.width - dx];
  const nearest = Math.min(...distances);
  strips.forEach((strip, i) => {
    strip.style.transform = i < 2 ? `translateX(${dx - 146}px)` : `translateY(${dy - 90}px)`;
    strip.style.opacity = String(Math.max(0, 1 - (distances[i] - nearest * .8) / 130));
  });
}

function clearRim() {
  cancelAnimationFrame(frame);
  frame = 0;
  pointer = null;
  rim.remove();
}

function resumeSky() {
  scrollTimer = 0;
  aurora.value?.classList.remove("is-scrolling");
}

// 滚动时冻结光带，避免高分屏上整个背景与列表同时合成。
function pauseForScroll() {
  if (!scrollTimer) {
    clearRim();
    aurora.value?.classList.add("is-scrolling");
  }
  window.clearTimeout(scrollTimer);
  scrollTimer = window.setTimeout(resumeSky, 160);
}

function reset() {
  window.clearTimeout(scrollTimer);
  resumeSky();
  clearRim();
  landscape.value?.style.removeProperty("transform");
  aurora.value?.style.removeProperty("transform");
}

function move(event: PointerEvent) {
  if (scrollTimer || !motion.matches || event.pointerType === "touch") return;
  pointer = event;
  if (!frame) frame = requestAnimationFrame(paint);
}

watch(() => store.theme, drawSky, { flush: "post" });
onMounted(() => {
  drawSky();
  const options = { signal: events.signal, passive: true };
  window.addEventListener("pointermove", move, options);
  document.addEventListener("scroll", pauseForScroll, { ...options, capture: true });
  window.addEventListener("resize", reset, options);
  document.documentElement.addEventListener("pointerleave", reset, options);
  window.addEventListener("pointercancel", reset, options);
  window.addEventListener("blur", reset, options);
  document.addEventListener("visibilitychange", reset, options);
  motion.addEventListener("change", reset, options);
});

onBeforeUnmount(() => {
  events.abort();
  reset();
});
</script>
