<template>
  <div class="stack">
    <form class="card" @submit.prevent="compare">
      <p class="eyebrow">Benchmark</p>
      <h2>Before vs after comparison</h2>
      <div class="grid grid--2">
        <label class="field"
          >Baseline<select v-model="baseline" required>
            <option
              v-for="a in analyses.analyses"
              :key="a.analysisId"
              :value="a.analysisId"
            >
              {{ a.sqlQuery.slice(0, 60) }}
            </option>
          </select></label
        ><label class="field"
          >Optimized<select v-model="optimized" required>
            <option
              v-for="a in analyses.analyses"
              :key="a.analysisId"
              :value="a.analysisId"
            >
              {{ a.sqlQuery.slice(0, 60) }}
            </option>
          </select></label
        >
      </div>
      <button class="button" :disabled="reports.loading || !canCompare">
        Compare analyses
      </button>
      <p v-if="baseline && optimized && !canCompare" class="muted">
        Select two different analyses to compare.
      </p>
      <p v-if="reports.error" class="error-text">{{ reports.error }}</p>
    </form>
    <section v-if="benchmark" class="grid grid--3">
      <StatCard
        label="Execution improvement"
        :value="`${benchmark.executionImprovementPercent.toFixed(2)}%`"
        hint="Positive is faster"
        tone="success"
      /><StatCard
        label="Planning improvement"
        :value="`${benchmark.planningImprovementPercent.toFixed(2)}%`"
        hint="Planning delta"
        tone="info"
      /><StatCard
        label="Buffer improvement"
        :value="`${benchmark.bufferImprovementPercent.toFixed(2)}%`"
        hint="I/O delta"
        tone="warning"
      />
    </section>
  </div>
</template>
<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import StatCard from "@/components/StatCard.vue";
import { useAnalysisStore } from "@/stores/analysis";
import { useReportStore } from "@/stores/report";
const analyses = useAnalysisStore(),
  reports = useReportStore(),
  baseline = ref(""),
  optimized = ref(""),
  benchmark = computed(() => reports.currentBenchmark),
  canCompare = computed(
    () =>
      Boolean(baseline.value) &&
      Boolean(optimized.value) &&
      baseline.value !== optimized.value,
  );
onMounted(async () => {
  await analyses.refreshAnalyses();
  baseline.value = analyses.analyses[1]?.analysisId ?? "";
  optimized.value = analyses.analyses[0]?.analysisId ?? "";
});
const compare = () => {
  if (canCompare.value)
    return reports.createBenchmark(baseline.value, optimized.value);
  return Promise.resolve(null);
};
</script>
