<template>
  <div class="stack">
    <div class="hero card">
      <div>
        <p class="eyebrow">Overview</p>
        <h2>Database health at a glance</h2>
        <p class="muted">
          Track recent analyses, recommendations, and rule activity in one
          place.
        </p>
      </div>
      <div class="hero__score">
        <span class="hero__ring">{{ healthScore }}</span>
        <div>
          <p class="muted">Global health</p>
          <strong>{{ healthLabel }}</strong>
        </div>
      </div>
    </div>

    <section v-if="error" class="card error-card">
      <strong>Backend unavailable</strong>
      <p class="muted">{{ error }}</p>
    </section>

    <section class="grid grid--4">
      <StatCard
        label="Health score"
        :value="`${healthScore}/100`"
        hint="Derived from current data"
        delta="Live"
        tone="success"
      />
      <StatCard
        label="Recent analyses"
        :value="recentAnalyses.length.toString()"
        hint="Loaded from API"
        delta="Live"
        tone="info"
      />
      <StatCard
        label="Top recommendations"
        :value="topRecommendationCount.toString()"
        hint="From the latest analysis"
        delta="Live"
        tone="warning"
      />
      <StatCard
        label="Latest detected issues"
        :value="latestIssueCount.toString()"
        hint="From the latest analysis"
        delta="Live"
        tone="danger"
      />
      <StatCard
        label="Active rules"
        :value="rulesCount.toString()"
        hint="Loaded from API"
        delta="Live"
        tone="success"
      />
    </section>

    <section class="grid grid--2">
      <article class="card">
        <h3>Recent Analyses</h3>
        <ul class="list">
          <li v-for="analysis in recentAnalyses" :key="analysis.analysisId">
            {{ analysis.status }} - {{ analysis.sqlQuery }}
          </li>
          <li v-if="recentAnalyses.length === 0" class="muted">
            No analyses loaded yet.
          </li>
        </ul>
      </article>
      <article class="card">
        <h3>Top Issues</h3>
        <ul class="list">
          <li v-for="rule in highlightedRules" :key="rule.identifier">
            {{ rule.name }} - {{ rule.category }}
          </li>
          <li v-if="highlightedRules.length === 0" class="muted">
            No rules loaded yet.
          </li>
        </ul>
      </article>
    </section>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import StatCard from "@/components/StatCard.vue";
import { listRules } from "@/api/autodba";
import type { RuleMetadata } from "@/types/api";
import { useAnalysisStore } from "@/stores/analysis";
import { useConnectionStore } from "@/stores/connection";
import { useNotificationStore } from "@/stores/notification";

const analysisStore = useAnalysisStore();
const connectionStore = useConnectionStore();
const notificationStore = useNotificationStore();

const rules = ref<RuleMetadata[]>([]);

const highlightedRules = computed(() => rules.value.slice(0, 3));
const healthScore = computed(() => {
  const report = analysisStore.currentAnalysis?.healthReport;
  if (!report) return 72;
  const values = Object.entries(report)
    .filter(
      ([key, value]) => key.endsWith("Health") && typeof value === "number",
    )
    .map(([, value]) => value as number);
  return values.length
    ? Math.round(values.reduce((sum, value) => sum + value, 0) / values.length)
    : 72;
});
const healthLabel = computed(() =>
  healthScore.value >= 80 ? "Good" : "Needs attention",
);
const recentAnalyses = computed(() => analysisStore.analyses.slice(0, 5));
const topRecommendationCount = computed(
  () => analysisStore.currentAnalysis?.recommendations.length ?? 0,
);
const latestIssueCount = computed(
  () => analysisStore.currentAnalysis?.issues.length ?? 0,
);
const rulesCount = computed(() => rules.value.length);
const error = computed(() => analysisStore.error ?? connectionStore.error);

onMounted(async () => {
  await Promise.all([
    connectionStore.refreshConnections(),
    analysisStore.refreshAnalyses(),
  ]);

  const latestAnalysis = analysisStore.analyses[0];
  if (latestAnalysis) {
    await analysisStore.loadAnalysis(latestAnalysis.analysisId);
  }

  try {
    rules.value = await listRules();
  } catch (caughtError) {
    notificationStore.push(
      "warning",
      caughtError instanceof Error
        ? caughtError.message
        : "Failed to load rules",
    );
  }
});
</script>
