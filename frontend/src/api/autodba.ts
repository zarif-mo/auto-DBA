import api from "./client";
import type {
  ApiSuccess,
  AnalysisDetail,
  AnalysisSummary,
  BenchmarkSummary,
  ConnectionSummary,
  ConnectionInput,
  ReportSummary,
  RuleMetadata,
} from "@/types/api";

export async function fetchHealth() {
  const { data } = await api.get<ApiSuccess<{ status: string }>>("/health");
  return data.data;
}

export async function listConnections() {
  const { data } =
    await api.get<ApiSuccess<ConnectionSummary[]>>("/connections");
  return data.data;
}

export async function createConnection(input: ConnectionInput) {
  const { data } = await api.post<ApiSuccess<{ connectionId: string }>>(
    "/connections",
    input,
  );
  return data.data;
}

export async function deleteConnection(connectionId: string) {
  await api.delete(`/connections/${connectionId}`);
}

export async function validateConnection(connectionId: string) {
  const { data } = await api.post<ApiSuccess<{ valid: boolean }>>(
    `/connections/${connectionId}/validate`,
  );
  return data.data;
}

export async function startAnalysis(
  connectionId: string,
  sql: string,
  analyze: boolean,
) {
  const { data } = await api.post<ApiSuccess<{ analysisId: string }>>(
    "/analyses",
    {
      connectionId,
      sql,
      analyze,
    },
  );
  return data.data;
}

export async function listAnalyses() {
  const { data } = await api.get<
    ApiSuccess<{
      items: AnalysisSummary[];
      total: number;
      page: number;
      pageSize: number;
    }>
  >("/analyses");
  return data.data;
}

export async function getAnalysis(analysisId: string) {
  const { data } = await api.get<ApiSuccess<AnalysisDetail>>(
    `/analyses/${analysisId}`,
  );
  return data.data;
}

export async function generateReport(analysisId: string) {
  const { data } = await api.post<ApiSuccess<ReportSummary>>(
    `/reports/${analysisId}`,
  );
  return data.data;
}

export async function listRules() {
  const { data } = await api.get<ApiSuccess<RuleMetadata[]>>("/rules");
  return data.data;
}

export async function updateRule(
  identifier: string,
  enabled: boolean,
  thresholds: Record<string, number>,
) {
  const { data } = await api.put<
    ApiSuccess<{ identifier: string; enabled: boolean }>
  >(`/rules/${encodeURIComponent(identifier)}`, { enabled, thresholds });
  return data.data;
}

export async function getSettings() {
  const { data } =
    await api.get<ApiSuccess<Record<string, unknown>>>("/settings");
  return data.data;
}

export async function updateSettings(values: Record<string, unknown>) {
  const { data } = await api.put<ApiSuccess<Record<string, unknown>>>(
    "/settings",
    { values },
  );
  return data.data;
}

export async function compareBenchmarks(
  baselineAnalysisId: string,
  optimizedAnalysisId: string,
) {
  const { data } = await api.post<ApiSuccess<BenchmarkSummary>>("/benchmarks", {
    baselineAnalysisId,
    optimizedAnalysisId,
  });
  return data.data;
}

export async function getBenchmark(benchmarkId: string) {
  const { data } = await api.get<ApiSuccess<BenchmarkSummary>>(
    `/benchmarks/${benchmarkId}`,
  );
  return data.data;
}
