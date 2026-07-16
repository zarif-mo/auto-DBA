<template>
  <article class="card">
    <p class="eyebrow">History</p>
    <h2>Analysis history</h2>
    <input
      v-model="search"
      placeholder="Filter SQL or status"
      aria-label="Filter analyses"
    />
    <div class="table-wrap">
      <table>
        <thead>
          <tr
            v-for="headerGroup in table.getHeaderGroups()"
            :key="headerGroup.id"
          >
            <th v-for="header in headerGroup.headers" :key="header.id">
              <FlexRender
                v-if="!header.isPlaceholder"
                :render="header.column.columnDef.header"
                :props="header.getContext()"
              />
            </th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="row in table.getRowModel().rows" :key="row.id">
            <td v-for="cell in row.getVisibleCells()" :key="cell.id">
              <FlexRender
                :render="cell.column.columnDef.cell"
                :props="cell.getContext()"
              />
            </td>
          </tr>
        </tbody>
      </table>
    </div>
    <p v-if="!filtered.length" class="muted">No matching analyses.</p>
  </article>
</template>
<script setup lang="ts">
import {
  FlexRender,
  createColumnHelper,
  getCoreRowModel,
  useVueTable,
} from "@tanstack/vue-table";
import { computed, h, onMounted, ref } from "vue";
import { RouterLink } from "vue-router";
import { useAnalysisStore } from "@/stores/analysis";
import type { AnalysisSummary } from "@/types/api";
const store = useAnalysisStore();
const search = ref("");
const filtered = computed(() =>
  store.analyses.filter((x) =>
    `${x.status} ${x.sqlQuery}`
      .toLowerCase()
      .includes(search.value.toLowerCase()),
  ),
);
const formatDate = (v: string | null) =>
  v ? new Date(v).toLocaleString() : "—";
const column = createColumnHelper<AnalysisSummary>();
const columns = [
  column.accessor("status", { header: "Status" }),
  column.accessor("sqlQuery", {
    header: "SQL",
    cell: (info) =>
      h(RouterLink, { to: `/analyses/${info.row.original.analysisId}` }, () =>
        info.getValue(),
      ),
  }),
  column.accessor("completedAt", {
    header: "Completed",
    cell: (info) => formatDate(info.getValue()),
  }),
];
const table = useVueTable({
  get data() {
    return filtered.value;
  },
  columns,
  getCoreRowModel: getCoreRowModel(),
});
onMounted(() => void store.refreshAnalyses());
</script>
