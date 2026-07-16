import { defineStore } from "pinia";

export const useSettingsStore = defineStore("settings", {
  state: () => ({
    theme: "dark",
    language: "en",
    compactMode: true,
  }),
});
