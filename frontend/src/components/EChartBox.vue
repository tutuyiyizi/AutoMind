<template>
  <div ref="elRef" :style="{ width: '100%', height: height || '320px' }"></div>
</template>

<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, watch } from "vue";
import * as echarts from "echarts";

const props = defineProps<{
  option: Record<string, any>;
  height?: string;
}>();

const elRef = ref<HTMLElement | null>(null);
let chart: echarts.ECharts | null = null;
let ro: ResizeObserver | null = null;

function renderChart() {
  if (!elRef.value || !props.option) return;
  chart ??= echarts.init(elRef.value, "dark");
  chart.setOption({ backgroundColor: "transparent", ...props.option }, true);
}

onMounted(() => {
  renderChart();
  if (elRef.value && typeof ResizeObserver !== "undefined") {
    ro = new ResizeObserver(() => chart?.resize());
    ro.observe(elRef.value);
  }
});

watch(
  () => props.option,
  () => renderChart(),
  { deep: true }
);

onBeforeUnmount(() => {
  ro?.disconnect();
  chart?.dispose();
  chart = null;
});
</script>
