export type ApiSuccess<T> = {
  success: true;
  data: T;
};

export type ApiError = {
  success: false;
  error: {
    code: string;
    message: string;
  };
};

export type ConnectionSummary = {
  connectionId: string;
  name: string;
  host: string;
  port: number;
  databaseName: string;
  username: string;
  sslMode: string;
  connectTimeout: number;
  isActive: boolean;
};

export type AnalysisSummary = {
  analysisId: string;
  connectionId: string;
  sqlQuery: string;
  status: string;
  startedAt: string | null;
  completedAt: string | null;
};

export type AnalysisDetail = AnalysisSummary & {
  queryFingerprint: string;
  postgresVersion: string | null;
  executionMode: string;
  healthReport: Record<string, unknown> | null;
  issues: Array<Record<string, unknown>>;
  recommendations: Array<Record<string, unknown>>;
  query: { queryType: string; referencedTables: string[] } | null;
  executionPlan: ExecutionPlan | null;
};

export type ExecutionOperator = {
  operatorId: string;
  operatorType: string;
  startupCost: number;
  totalCost: number;
  estimatedRows: number;
  actualRows: number | null;
  actualTotalTime: number | null;
  relationName: string | null;
  childOperators: ExecutionOperator[];
};

export type ExecutionPlan = {
  planningTimeMs: number | null;
  executionTimeMs: number | null;
  rootOperator: ExecutionOperator;
};

export type ConnectionInput = {
  name: string;
  host: string;
  port: number;
  databaseName: string;
  username: string;
  password: string;
  sslMode: string;
  connectTimeout: number;
};

export type ReportSummary = {
  reportId: string;
  analysisId: string;
  summary: string;
  findings: Record<string, unknown>;
  renderedMarkdown: string;
  createdAt: string;
};

export type BenchmarkSummary = {
  benchmarkId: string;
  analysisId: string;
  baselineAnalysisId: string;
  optimizedAnalysisId: string;
  baselineExecutionMs: number;
  optimizedExecutionMs: number;
  executionImprovementPercent: number;
  planningImprovementPercent: number;
  bufferImprovementPercent: number;
  notes: string | null;
  createdAt: string | null;
};

export type RuleMetadata = {
  identifier: string;
  name: string;
  category: string;
  version: string;
  description: string;
  author: string;
  enabledByDefault: boolean;
};
