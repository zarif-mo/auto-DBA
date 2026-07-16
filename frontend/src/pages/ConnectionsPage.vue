<template>
  <div class="stack">
    <form class="card form-grid" @submit.prevent="save">
      <div class="form-grid__heading">
        <p class="eyebrow">Connections</p>
        <h2>Add PostgreSQL connection</h2>
      </div>
      <label class="field">Name<input v-model="form.name" required /></label>
      <label class="field">Host<input v-model="form.host" required /></label>
      <label class="field"
        >Port<input
          v-model.number="form.port"
          type="number"
          min="1"
          max="65535"
          required
      /></label>
      <label class="field"
        >Database<input v-model="form.databaseName" required
      /></label>
      <label class="field"
        >Username<input v-model="form.username" required
      /></label>
      <label class="field"
        >Password<input
          v-model="form.password"
          type="password"
          required
          autocomplete="new-password"
      /></label>
      <label class="field"
        >SSL mode<select v-model="form.sslMode">
          <option>prefer</option>
          <option>require</option>
          <option>verify-full</option>
          <option>disable</option>
        </select></label
      >
      <div>
        <button class="button" :disabled="saving">
          {{ saving ? "Validating…" : "Validate and save" }}
        </button>
      </div>
      <p v-if="message" class="muted" role="status">{{ message }}</p>
    </form>
    <article class="card">
      <h3>Saved connections</h3>
      <div v-if="connectionStore.connections.length" class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Name</th>
              <th>Server</th>
              <th>Database</th>
              <th>Actions</th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="connection in connectionStore.connections"
              :key="connection.connectionId"
            >
              <td>{{ connection.name }}</td>
              <td>{{ connection.host }}:{{ connection.port }}</td>
              <td>{{ connection.databaseName }}</td>
              <td class="actions">
                <button
                  class="button button--ghost"
                  @click="test(connection.connectionId)"
                >
                  Test</button
                ><button
                  class="button button--danger"
                  @click="remove(connection.connectionId)"
                >
                  Delete
                </button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      <p v-else class="muted">No connections saved. Add one above.</p>
    </article>
  </div>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from "vue";
import {
  createConnection,
  deleteConnection,
  validateConnection,
} from "@/api/autodba";
import { useConnectionStore } from "@/stores/connection";

const connectionStore = useConnectionStore();
const saving = ref(false);
const message = ref("");
const form = reactive({
  name: "",
  host: "localhost",
  port: 5432,
  databaseName: "postgres",
  username: "postgres",
  password: "",
  sslMode: "prefer",
  connectTimeout: 10,
});
onMounted(() => void connectionStore.refreshConnections());

async function save() {
  saving.value = true;
  message.value = "";
  try {
    await createConnection({ ...form });
    form.password = "";
    await connectionStore.refreshConnections();
    message.value = "Connection validated and saved.";
  } catch (caught) {
    message.value =
      caught instanceof Error ? caught.message : "Connection failed";
  } finally {
    saving.value = false;
  }
}
async function test(id: string) {
  try {
    await validateConnection(id);
    message.value = "Connection is valid.";
  } catch (caught) {
    message.value =
      caught instanceof Error ? caught.message : "Validation failed";
  }
}
async function remove(id: string) {
  if (!confirm("Delete this connection profile?")) return;
  await deleteConnection(id);
  await connectionStore.refreshConnections();
}
</script>
