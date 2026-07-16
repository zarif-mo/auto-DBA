<template>
  <form class="stack" @submit.prevent="submit">
    <article class="card">
      <p class="eyebrow">New analysis</p>
      <h2>Run a diagnostic session</h2>
      <label class="field"
        >Connection
        <select v-model="connectionId" required>
          <option value="" disabled>Select a connection</option>
          <option
            v-for="item in connections.connections"
            :key="item.connectionId"
            :value="item.connectionId"
          >
            {{ item.name }} — {{ item.host }}
          </option>
        </select>
      </label>
      <label class="field">SQL<SqlEditor v-model="sql" /></label>
      <label class="checkbox"
        ><input v-model="analyze" type="checkbox" /> Execute with EXPLAIN
        ANALYZE</label
      >
      <p class="muted">
        Disable runtime analysis for INSERT, UPDATE, or DELETE. AutoDBA never
        executes those statements.
      </p>
      <button
        class="button"
        type="submit"
        :disabled="submitting || !connectionId"
      >
        {{ submitting ? "Analyzing…" : "Analyze query" }}
      </button>
      <p v-if="error" class="error-text" role="alert">{{ error }}</p>
    </article>
  </form>
</template>

<script setup lang="ts">
import { onMounted, ref } from "vue";
import { useRouter } from "vue-router";
import { useField, useForm } from "vee-validate";
import { z } from "zod";
import { startAnalysis } from "@/api/autodba";
import SqlEditor from "@/components/SqlEditor.vue";
import { useConnectionStore } from "@/stores/connection";

const router = useRouter();
const connections = useConnectionStore();
const schema = z.object({
  connectionId: z.string().uuid("Select a valid connection."),
  sql: z
    .string()
    .trim()
    .min(1, "SQL is required.")
    .max(100_000, "SQL is too large."),
  analyze: z.boolean(),
});
type AnalysisForm = z.infer<typeof schema>;
const { handleSubmit, setErrors } = useForm<AnalysisForm>({
  initialValues: {
    connectionId: "",
    sql: "SELECT *\nFROM pg_catalog.pg_tables\nLIMIT 20;",
    analyze: true,
  },
});
const { value: connectionId } = useField<string>("connectionId");
const { value: sql } = useField<string>("sql");
const { value: analyze } = useField<boolean>("analyze");
const submitting = ref(false);
const error = ref("");

onMounted(async () => {
  await connections.refreshConnections();
  connectionId.value = connections.activeConnectionId ?? "";
});

const submit = handleSubmit(async (values) => {
  const parsed = schema.safeParse(values);
  if (!parsed.success) {
    const formErrors: Partial<Record<keyof AnalysisForm, string>> = {};
    for (const issue of parsed.error.issues) {
      const field = issue.path[0] as keyof AnalysisForm;
      formErrors[field] ??= issue.message;
    }
    setErrors(formErrors);
    error.value = parsed.error.issues[0]?.message ?? "Check the form values.";
    return;
  }
  submitting.value = true;
  error.value = "";
  try {
    const result = await startAnalysis(
      parsed.data.connectionId,
      parsed.data.sql,
      parsed.data.analyze,
    );
    await router.push(`/analyses/${result.analysisId}`);
  } catch (caught) {
    error.value = caught instanceof Error ? caught.message : "Analysis failed";
  } finally {
    submitting.value = false;
  }
});
</script>
