<template>
  <NConfigProvider>
    <NMessageProvider>
      <MainLayout>
        <RouterView />
      </MainLayout>
    </NMessageProvider>
  </NConfigProvider>
</template>

<script setup lang="ts">
import { RouterView } from "vue-router";
import { NConfigProvider, NMessageProvider } from "naive-ui";
import MainLayout from "@/layouts/MainLayout.vue";
</script>
