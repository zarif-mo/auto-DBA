import { defineStore } from "pinia";
import { compareBenchmarks, generateReport, getBenchmark } from "@/api/autodba";
import type { BenchmarkSummary, ReportSummary } from "@/types/api";

export const useReportStore = defineStore("report", {
  state: () => ({
    reports: [] as ReportSummary[],
    currentReport: null as ReportSummary | null,
    currentBenchmark: null as BenchmarkSummary | null,
    loading: false,
    error: null as string | null,
  }),
  actions: {
    async createReport(analysisId: string) {
      this.loading = true;
      this.error = null;
      try {
        this.currentReport = await generateReport(analysisId);
        return this.currentReport;
      } catch (error) {
        this.error =
          error instanceof Error ? error.message : "Failed to generate report";
        return null;
      } finally {
        this.loading = false;
      }
    },
    async createBenchmark(
      baselineAnalysisId: string,
      optimizedAnalysisId: string,
    ) {
      this.loading = true;
      this.error = null;
      try {
        const result = await compareBenchmarks(
          baselineAnalysisId,
          optimizedAnalysisId,
        );
        this.currentBenchmark = await getBenchmark(result.benchmarkId);
        return this.currentBenchmark;
      } catch (error) {
        this.error =
          error instanceof Error ? error.message : "Failed to create benchmark";
        return null;
      } finally {
        this.loading = false;
      }
    },
  },
});
