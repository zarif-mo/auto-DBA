<template>
  <div class="stack">
    <article class="card">
      <p class="eyebrow">Analysis detail</p>
      <h2>{{ analysis?.status ?? "Loading analysis…" }}</h2>
      <pre v-if="analysis" class="code-block">{{ analysis.sqlQuery }}</pre>
      <p v-if="store.error" class="error-text">{{ store.error }}</p>
    </article>
    <section v-if="analysis" class="grid grid--4">
      <StatCard
        label="Database health"
        :value="score('databaseHealth')"
        hint="Weighted overall score"
        tone="success"
      />
      <StatCard
        label="Execution"
        :value="score('executionHealth')"
        hint="Scan, join, and sort quality"
        tone="info"
      />
      <StatCard
        label="Execution time"
        :value="metric('executionTimeMs')"
        hint="PostgreSQL runtime"
        tone="warning"
      />
      <StatCard
        label="Issues"
        :value="String(analysis.issues.length)"
        hint="Deterministic findings"
        tone="danger"
      />
    </section>
    <section v-if="analysis" class="grid grid--2">
      <article class="card">
        <h3>Execution plan</h3>
        <div class="plan-toolbar">
          <input
            v-model="planSearch"
            placeholder="Search operators"
            aria-label="Search plan"
          />
        </div>
        <ExecutionPlanFlow
          v-if="analysis.executionPlan"
          :root="analysis.executionPlan.rootOperator"
          :search="planSearch"
        />
        <p v-else class="muted">No execution plan was stored.</p>
      </article>
      <article class="card">
        <h3>Recommendations</h3>
        <article
          v-for="rec in analysis.recommendations"
          :key="String(rec.recommendationId)"
          class="recommendation"
        >
          <div class="recommendation__heading">
            <strong>{{ rec.title }}</strong
            ><span class="badge warning">{{ rec.expectedImpact }}</span>
          </div>
          <p>{{ rec.description }}</p>
          <p class="muted"><strong>Why:</strong> {{ rec.rationale }}</p>
          <details v-if="explanation(rec)" class="explanation">
            <summary>Explanation chain</summary>
            <p>
              <strong>Diagnosis:</strong>
              {{ explanation(rec)?.diagnosisSummary }}
            </p>
            <p>
              <strong>Evidence:</strong>
              {{ JSON.stringify(explanation(rec)?.evidence) }}
            </p>
            <p>
              <strong>Expected improvement:</strong>
              {{ explanation(rec)?.expectedImprovement }}
            </p>
          </details>
          <pre v-if="rec.implementationSql" class="code-block">{{
            rec.implementationSql
          }}</pre>
        </article>
        <p v-if="!analysis.recommendations.length" class="muted">
          No recommendations—this plan did not trigger enabled rules.
        </p>
      </article>
    </section>
    <article v-if="analysis?.healthReport" class="card">
      <h3>Health profile</h3>
      <HealthChart :report="analysis.healthReport" />
    </article>
    <article v-if="analysis" class="card">
      <h3>Evidence</h3>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Severity</th>
              <th>Finding</th>
              <th>Rule</th>
              <th>Evidence</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="issue in analysis.issues" :key="String(issue.issueId)">
              <td>{{ issue.severity }}</td>
              <td>{{ issue.issueType }}</td>
              <td>{{ issue.ruleIdentifier }}</td>
              <td>
                <code>{{ JSON.stringify(issue.evidence) }}</code>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      <button
        class="button"
        :disabled="reportStore.loading"
        @click="makeReport"
      >
        Generate Markdown report
      </button>
      <pre v-if="reportStore.currentReport" class="code-block">{{
        reportStore.currentReport.renderedMarkdown
      }}</pre>
    </article>
  </div>
</template>
<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { useRoute } from "vue-router";
import StatCard from "@/components/StatCard.vue";
import ExecutionPlanFlow from "@/components/ExecutionPlanFlow.vue";
import HealthChart from "@/components/HealthChart.vue";
import { useAnalysisStore } from "@/stores/analysis";
import { useReportStore } from "@/stores/report";

const route = useRoute();
const store = useAnalysisStore();
const reportStore = useReportStore();
const planSearch = ref("");
const analysis = computed(() => store.currentAnalysis);
const score = (key: string) =>
  analysis.value?.healthReport
    ? `${String(analysis.value.healthReport[key] ?? "—")}/100`
    : "—";
const metric = (key: string) =>
  analysis.value?.executionPlan
    ? `${String((analysis.value.executionPlan as unknown as Record<string, unknown>)[key] ?? "—")} ms`
    : "—";
const explanation = (recommendation: Record<string, unknown>) =>
  recommendation.explanationChain as Record<string, unknown> | undefined;
async function makeReport() {
  if (analysis.value) await reportStore.createReport(analysis.value.analysisId);
}
onMounted(() => {
  const id = route.params.analysisId;
  if (typeof id === "string") void store.loadAnalysis(id);
});
</script>
