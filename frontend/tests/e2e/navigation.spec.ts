import { expect, test } from "@playwright/test";
import type { Page } from "@playwright/test";

const analysisId = "11111111-1111-4111-8111-111111111111";

async function mockApi(page: Page) {
  await page.route("**/api/v1/**", (route) => {
    const path = new URL(route.request().url()).pathname;
    let data: unknown = {};
    if (path === "/api/v1/connections") data = [];
    else if (path === "/api/v1/analyses")
      data = { items: [], total: 0, page: 1, pageSize: 20 };
    else if (path === "/api/v1/rules") data = [];
    else if (path === "/api/v1/settings") data = {};
    else if (path === `/api/v1/analyses/${analysisId}`)
      data = {
        analysisId,
        connectionId: "22222222-2222-4222-8222-222222222222",
        sqlQuery: "SELECT * FROM orders",
        status: "COMPLETED",
        startedAt: "2026-01-01T00:00:00Z",
        completedAt: "2026-01-01T00:00:01Z",
        queryFingerprint: "fingerprint",
        postgresVersion: "17.5",
        executionMode: "EXPLAIN_ANALYZE",
        query: { queryType: "SELECT", referencedTables: ["orders"] },
        healthReport: {
          databaseHealth: 80,
          queryHealth: 85,
          executionHealth: 75,
          indexHealth: 70,
          statisticsHealth: 90,
          plannerHealth: 80,
        },
        executionPlan: {
          planningTimeMs: 1,
          executionTimeMs: 10,
          rootOperator: {
            operatorId: "root",
            operatorType: "Seq Scan",
            startupCost: 0,
            totalCost: 100,
            estimatedRows: 1000,
            actualRows: 1000,
            actualTotalTime: 10,
            relationName: "orders",
            childOperators: [],
          },
        },
        issues: [
          {
            issueId: "issue",
            severity: "High",
            issueType: "Sequential Scan",
            ruleIdentifier: "scan.sequential_scan",
            evidence: { rows: 1000 },
          },
        ],
        recommendations: [
          {
            recommendationId: "recommendation",
            title: "Review index strategy",
            description: "An index may reduce scanned rows.",
            rationale: "A large sequential scan was observed.",
            expectedImpact: "High",
            explanationChain: {
              diagnosisSummary: "No selective path was available.",
              evidence: { rows: 1000 },
              expectedImprovement: "Potential high impact after benchmarking.",
            },
          },
        ],
      };
    return route.fulfill({
      contentType: "application/json",
      body: JSON.stringify({ success: true, data }),
    });
  });
}

test("deep-linked analysis form is accessible", async ({ page }) => {
  await mockApi(page);
  await page.goto("/analyses/new");
  await expect(
    page.getByRole("heading", { name: "Run a diagnostic session" }),
  ).toBeVisible();
  await expect(
    page.getByRole("button", { name: "Analyze query" }),
  ).toBeVisible();
});

test("primary dashboard routes render from API contracts", async ({ page }) => {
  await mockApi(page);
  const routes = [
    ["/dashboard", "Database health at a glance"],
    ["/analyses/history", "Analysis history"],
    ["/benchmark", "Before vs after comparison"],
    ["/connections", "Add PostgreSQL connection"],
    ["/rules", "Diagnostic rule configuration"],
    ["/settings", "Application preferences"],
  ];
  for (const [path, heading] of routes) {
    await page.goto(path);
    await expect(page.getByRole("heading", { name: heading })).toBeVisible();
  }
});

test("analysis detail renders plan, health, evidence, and explanation", async ({
  page,
}) => {
  await mockApi(page);
  await page.goto(`/analyses/${analysisId}`);
  await expect(page.getByRole("heading", { name: "COMPLETED" })).toBeVisible();
  await expect(page.getByText("Review index strategy")).toBeVisible();
  await page.getByText("Explanation chain").click();
  await expect(
    page.getByText("No selective path was available."),
  ).toBeVisible();
  await expect(page.getByLabel("Execution plan graph")).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "Health profile" }),
  ).toBeVisible();
});
