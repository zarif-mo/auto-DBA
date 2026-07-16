<template>
  <article class="card stat-card">
    <p class="stat-card__label">{{ label }}</p>
    <div class="stat-card__value-row">
      <strong class="stat-card__value">{{ value }}</strong>
      <span v-if="delta" class="badge" :class="deltaClass">{{ delta }}</span>
    </div>
    <p class="stat-card__hint">{{ hint }}</p>
  </article>
</template>

<script setup lang="ts">
import { computed } from "vue";

const props = defineProps<{
  label: string;
  value: string;
  hint: string;
  delta?: string;
  tone?: "success" | "warning" | "danger" | "info";
}>();

const deltaClass = computed(() => props.tone ?? "info");
</script>
