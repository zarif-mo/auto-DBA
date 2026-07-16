<template>
  <aside class="sidebar">
    <nav class="nav">
      <RouterLink
        v-for="item in items"
        :key="item.path"
        :to="item.path"
        class="nav__item"
      >
        <component :is="item.icon" :size="17" aria-hidden="true" />
        {{ item.label }}
      </RouterLink>
    </nav>
  </aside>
</template>

<script setup lang="ts">
import {
  Activity,
  BarChart3,
  CircleHelp,
  Database,
  FileClock,
  FlaskConical,
  PlusCircle,
  Settings,
} from "@lucide/vue";

const items = [
  { path: "/dashboard", label: "Dashboard", icon: Activity },
  { path: "/analyses/new", label: "New Analysis", icon: PlusCircle },
  { path: "/analyses/history", label: "History", icon: FileClock },
  { path: "/benchmark", label: "Benchmark", icon: FlaskConical },
  { path: "/connections", label: "Connections", icon: Database },
  { path: "/rules", label: "Rules", icon: BarChart3 },
  { path: "/settings", label: "Settings", icon: Settings },
  { path: "/about", label: "About", icon: CircleHelp },
];
</script>
