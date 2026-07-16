<template>
  <form class="card form-grid" @submit.prevent="save">
    <div class="form-grid__heading">
      <p class="eyebrow">Settings</p>
      <h2>Application preferences</h2>
    </div>
    <label class="field"
      >Theme<select v-model="theme">
        <option value="dark">Dark</option>
        <option value="light">Light</option>
      </select></label
    ><label class="field"
      >Default analysis mode<select v-model="analysisMode">
        <option value="analyze">EXPLAIN ANALYZE</option>
        <option value="explain">EXPLAIN only</option>
      </select></label
    ><label class="field"
      >API bearer token<input
        v-model="token"
        type="password"
        autocomplete="off"
    /></label>
    <div><button class="button">Save settings</button></div>
    <p v-if="message" class="muted">{{ message }}</p>
  </form>
</template>
<script setup lang="ts">
import { onMounted, ref } from "vue";
import { getSettings, updateSettings } from "@/api/autodba";
const theme = ref(localStorage.getItem("autodba.theme") ?? "dark"),
  analysisMode = ref("analyze"),
  token = ref(globalThis.sessionStorage.getItem("autodba.apiToken") ?? ""),
  message = ref("");
onMounted(async () => {
  globalThis.document.documentElement.dataset.theme = theme.value;
  try {
    const values = await getSettings();
    analysisMode.value = String(values.defaultAnalysisMode ?? "analyze");
  } catch {
    message.value = "Using local settings.";
  }
});
async function save() {
  localStorage.setItem("autodba.theme", theme.value);
  globalThis.document.documentElement.dataset.theme = theme.value;
  if (token.value)
    globalThis.sessionStorage.setItem("autodba.apiToken", token.value);
  else globalThis.sessionStorage.removeItem("autodba.apiToken");
  await updateSettings({
    theme: theme.value,
    defaultAnalysisMode: analysisMode.value,
  });
  message.value = "Settings saved.";
}
</script>
