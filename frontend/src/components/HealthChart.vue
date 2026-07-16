<template>
  <div ref="chartElement" class="health-chart" role="img" :aria-label="label" />
</template>

<script setup lang="ts">
import * as echarts from "echarts/core";
import { RadarChart } from "echarts/charts";
import { LegendComponent, TooltipComponent } from "echarts/components";
import { CanvasRenderer } from "echarts/renderers";
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";

echarts.use([RadarChart, LegendComponent, TooltipComponent, CanvasRenderer]);

const props = defineProps<{ report: Record<string, unknown> }>();
const chartElement = ref<HTMLElement>();
let chart: echarts.ECharts | undefined;
const metrics = [
  ["Query", "queryHealth"],
  ["Execution", "executionHealth"],
  ["Index", "indexHealth"],
  ["Statistics", "statisticsHealth"],
  ["Planner", "plannerHealth"],
] as const;
const values = computed(() =>
  metrics.map(([, key]) => Number(props.report[key] ?? 0)),
);
const label = computed(
  () =>
    `Health scores: ${metrics.map(([name], index) => `${name} ${values.value[index]}`).join(", ")}`,
);

function render() {
  chart?.setOption({
    tooltip: {},
    radar: {
      indicator: metrics.map(([name]) => ({ name, max: 100 })),
      splitNumber: 4,
    },
    series: [
      { type: "radar", data: [{ name: "Health", value: values.value }] },
    ],
  });
}

onMounted(() => {
  if (chartElement.value) chart = echarts.init(chartElement.value);
  render();
  globalThis.addEventListener("resize", resize);
});
watch(values, render);
function resize() {
  chart?.resize();
}
onBeforeUnmount(() => {
  globalThis.removeEventListener("resize", resize);
  chart?.dispose();
});
</script>

<style scoped>
.health-chart {
  min-height: 320px;
  width: 100%;
}
</style>
