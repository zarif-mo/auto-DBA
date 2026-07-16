<template>
  <div class="shell">
    <AppHeader />
    <div class="shell__body">
      <AppSidebar />
      <main class="shell__main">
        <section class="content-panel">
          <slot />
        </section>
      </main>
    </div>
    <AppFooter />
  </div>
</template>

<script setup lang="ts">
import AppHeader from "@/components/AppHeader.vue";
import AppSidebar from "@/components/AppSidebar.vue";
import AppFooter from "@/components/AppFooter.vue";
</script>
