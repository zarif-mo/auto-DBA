<template>
  <div class="plan-flow" aria-label="Execution plan graph">
    <VueFlow
      :nodes="nodes"
      :edges="edges"
      fit-view-on-init
      :min-zoom="0.2"
      :max-zoom="2"
    />
  </div>
</template>

<script setup lang="ts">
import { computed } from "vue";
import { VueFlow, type Edge, type Node } from "@vue-flow/core";
import "@vue-flow/core/dist/style.css";
import "@vue-flow/core/dist/theme-default.css";
import type { ExecutionOperator } from "@/types/api";

const props = defineProps<{ root: ExecutionOperator; search: string }>();

const graph = computed(() => {
  const nodes: Node[] = [];
  const edges: Edge[] = [];
  const levels = new Map<number, number>();
  function visit(operator: ExecutionOperator, depth: number, parent?: string) {
    const position = levels.get(depth) ?? 0;
    levels.set(depth, position + 1);
    const text = `${operator.operatorType} ${operator.relationName ?? ""}`;
    const matched =
      !props.search || text.toLowerCase().includes(props.search.toLowerCase());
    nodes.push({
      id: operator.operatorId,
      position: { x: position * 260, y: depth * 150 },
      label: `${operator.operatorType}${operator.relationName ? ` — ${operator.relationName}` : ""}\nrows ${operator.actualRows ?? operator.estimatedRows} · cost ${operator.totalCost}`,
      class: matched ? "plan-flow__match" : "plan-flow__dim",
    });
    if (parent)
      edges.push({
        id: `${parent}-${operator.operatorId}`,
        source: parent,
        target: operator.operatorId,
      });
    operator.childOperators.forEach((child) =>
      visit(child, depth + 1, operator.operatorId),
    );
  }
  visit(props.root, 0);
  return { nodes, edges };
});
const nodes = computed(() => graph.value.nodes);
const edges = computed(() => graph.value.edges);
</script>

<style scoped>
.plan-flow {
  height: 520px;
  min-width: 0;
  max-width: 100%;
  overflow: hidden;
  border: 1px solid var(--line);
  border-radius: 10px;
}
:deep(.vue-flow__node) {
  white-space: pre-line;
  width: 220px;
  text-align: left;
}
:deep(.plan-flow__match) {
  border-color: var(--primary);
}
:deep(.plan-flow__dim) {
  opacity: 0.42;
}

@media (max-width: 720px) {
  .plan-flow {
    height: 420px;
  }
}
</style>
