<template>
  <li :class="['plan-node', matches && 'plan-node--match']">
    <details open>
      <summary>
        {{ node.operatorType
        }}<template v-if="node.relationName">
          — {{ node.relationName }}</template
        >
        · rows {{ node.actualRows ?? node.estimatedRows }} · cost
        {{ node.totalCost }}
      </summary>
      <ul v-if="node.childOperators.length">
        <ExecutionPlanNode
          v-for="child in node.childOperators"
          :key="child.operatorId"
          :node="child"
          :search="search"
        />
      </ul>
    </details>
  </li>
</template>

<script setup lang="ts">
import { computed } from "vue";
import type { ExecutionOperator } from "@/types/api";

const props = defineProps<{ node: ExecutionOperator; search: string }>();
const matches = computed(
  () =>
    !props.search ||
    `${props.node.operatorType} ${props.node.relationName ?? ""}`
      .toLowerCase()
      .includes(props.search.toLowerCase()),
);
</script>
