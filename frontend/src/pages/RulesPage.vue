<template>
  <article class="card">
    <p class="eyebrow">Rules</p>
    <h2>Diagnostic rule configuration</h2>
    <p class="muted">
      Rules execute in deterministic category and identifier order.
    </p>
    <div class="table-wrap">
      <table>
        <thead>
          <tr>
            <th>Enabled</th>
            <th>Name</th>
            <th>Category</th>
            <th>Version</th>
            <th>Description</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="rule in rules" :key="rule.identifier">
            <td>
              <input
                type="checkbox"
                :checked="enabled[rule.identifier]"
                :aria-label="`Enable ${rule.name}`"
                @change="toggle(rule.identifier, $event)"
              />
            </td>
            <td>{{ rule.name }}</td>
            <td>{{ rule.category }}</td>
            <td>{{ rule.version }}</td>
            <td>{{ rule.description }}</td>
          </tr>
        </tbody>
      </table>
    </div>
    <p v-if="message" class="muted" role="status">{{ message }}</p>
  </article>
</template>
<script setup lang="ts">
import { onMounted, reactive, ref } from "vue";
import { listRules, updateRule } from "@/api/autodba";
import type { RuleMetadata } from "@/types/api";
const rules = ref<RuleMetadata[]>([]),
  enabled = reactive<Record<string, boolean>>({}),
  message = ref("");
onMounted(async () => {
  rules.value = await listRules();
  for (const r of rules.value) enabled[r.identifier] = r.enabledByDefault;
});
async function toggle(id: string, event: Event) {
  const value = (event.target as HTMLInputElement).checked;
  try {
    await updateRule(id, value, {});
    enabled[id] = value;
    message.value = `${id} updated.`;
  } catch (caught) {
    message.value = caught instanceof Error ? caught.message : "Update failed";
  }
}
</script>
