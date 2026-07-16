import { beforeEach, describe, expect, it, vi } from "vitest";
import { createPinia, setActivePinia } from "pinia";

const api = vi.hoisted(() => ({
  listAnalyses: vi.fn(),
  getAnalysis: vi.fn(),
  listConnections: vi.fn(),
  generateReport: vi.fn(),
  compareBenchmarks: vi.fn(),
  getBenchmark: vi.fn(),
}));

vi.mock("@/api/autodba", () => api);

import { useAnalysisStore } from "@/stores/analysis";
import { useConnectionStore } from "@/stores/connection";
import { useNotificationStore } from "@/stores/notification";
import { useReportStore } from "@/stores/report";

describe("application stores", () => {
  beforeEach(() => {
    setActivePinia(createPinia());
    vi.clearAllMocks();
  });

  it("loads analysis summaries and details", async () => {
    const summary = {
      analysisId: "a",
      connectionId: "c",
      sqlQuery: "SELECT 1",
      status: "COMPLETED",
      startedAt: null,
      completedAt: null,
    };
    api.listAnalyses.mockResolvedValue({ items: [summary], total: 1 });
    api.getAnalysis.mockResolvedValue({ ...summary, issues: [] });
    const store = useAnalysisStore();
    await store.refreshAnalyses();
    await store.loadAnalysis("a");
    expect(store.analyses).toEqual([summary]);
    expect(store.total).toBe(1);
    expect(store.currentAnalysis?.analysisId).toBe("a");
    expect(store.loading).toBe(false);
  });

  it("exposes analysis and connection failures without leaving loading state", async () => {
    api.listAnalyses.mockRejectedValue(new Error("analysis unavailable"));
    api.listConnections.mockRejectedValue("offline");
    const analyses = useAnalysisStore();
    const connections = useConnectionStore();
    await analyses.refreshAnalyses();
    await connections.refreshConnections();
    expect(analyses.error).toBe("analysis unavailable");
    expect(connections.error).toBe("Failed to load connections");
    expect(analyses.loading || connections.loading).toBe(false);
  });

  it("selects the first connection and keeps an explicit active connection", async () => {
    const connections = [
      { connectionId: "first", name: "One" },
      { connectionId: "second", name: "Two" },
    ];
    api.listConnections.mockResolvedValue(connections);
    const store = useConnectionStore();
    await store.refreshConnections();
    expect(store.activeConnectionId).toBe("first");
    store.activeConnectionId = "second";
    await store.refreshConnections();
    expect(store.activeConnectionId).toBe("second");
  });

  it("creates reports and benchmark comparisons", async () => {
    api.generateReport.mockResolvedValue({ reportId: "report" });
    api.compareBenchmarks.mockResolvedValue({ benchmarkId: "benchmark" });
    api.getBenchmark.mockResolvedValue({
      benchmarkId: "benchmark",
      notes: null,
    });
    const store = useReportStore();
    expect((await store.createReport("analysis"))?.reportId).toBe("report");
    expect((await store.createBenchmark("before", "after"))?.benchmarkId).toBe(
      "benchmark",
    );
  });

  it("handles report errors and bounds notifications", async () => {
    api.generateReport.mockRejectedValue(new Error("render failed"));
    api.compareBenchmarks.mockRejectedValue("offline");
    const reports = useReportStore();
    expect(await reports.createReport("analysis")).toBeNull();
    expect(reports.error).toBe("render failed");
    expect(await reports.createBenchmark("before", "after")).toBeNull();
    expect(reports.error).toBe("Failed to create benchmark");

    const notifications = useNotificationStore();
    for (let index = 0; index < 7; index += 1)
      notifications.push("info", String(index));
    expect(notifications.items).toHaveLength(5);
    expect(notifications.items[0]?.message).toBe("6");
  });
});
