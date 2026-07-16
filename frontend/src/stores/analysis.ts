import { defineStore } from "pinia";
import { getAnalysis, listAnalyses } from "@/api/autodba";
import type { AnalysisDetail, AnalysisSummary } from "@/types/api";

export const useAnalysisStore = defineStore("analysis", {
  state: () => ({
    analyses: [] as AnalysisSummary[],
    currentAnalysis: null as AnalysisDetail | null,
    loading: false,
    error: null as string | null,
    selectedNodeId: null as string | null,
    total: 0,
  }),
  actions: {
    async refreshAnalyses() {
      this.loading = true;
      this.error = null;
      try {
        const result = await listAnalyses();
        this.analyses = result.items;
        this.total = result.total;
      } catch (error) {
        this.error =
          error instanceof Error ? error.message : "Failed to load analyses";
      } finally {
        this.loading = false;
      }
    },
    async loadAnalysis(analysisId: string) {
      this.loading = true;
      this.error = null;
      try {
        this.currentAnalysis = await getAnalysis(analysisId);
      } catch (error) {
        this.error =
          error instanceof Error ? error.message : "Failed to load analysis";
      } finally {
        this.loading = false;
      }
    },
  },
});
