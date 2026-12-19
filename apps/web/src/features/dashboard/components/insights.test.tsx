import type { Schemas } from "@payproof/api-client";
import { render, screen, within } from "@testing-library/react";
import { expect, test } from "vitest";
import { MetricsPanel } from "./metrics-panel";
import { RoleSummary } from "./role-summary";

const money = (amount: string, currency: "AZN" | "USD" = "AZN") => ({ amount, currency });
const metrics: Schemas["DashboardMetrics"] = {
  time_zone: "Asia/Baku",
  currency_totals: [
    { total: money("12000.00"), package_count: 3 },
    { total: money("500.00", "USD"), package_count: 1 },
  ],
  owners: [],
  daily: [],
  blocked: {
    package_count: 2,
    invoice_value: [{ total: money("9000.00"), package_count: 2 }],
    measurable_mismatch: [],
    unmeasured_package_count: 2,
    data_gap: true,
  },
  timings: { processing: null, first_resolution: null, last_resolution: null },
  overdue_tasks: { task_count: 1, package_count: 1 },
  problem_customers: [],
};
const dashboard = {
  package_count: 4,
  status_counts: { NEEDS_FIX: 2, READY_FOR_APPROVAL: 1 },
  ready_amounts: [{ total: money("700.00"), package_count: 1 }],
  open_problem_amounts: [],
  recent_approvals: [],
  rule_counts: [{ rule_id: "R-005", fail: 1, unknown: 0 }],
  metrics,
} as unknown as Schemas["Dashboard"];
const scope = { customer_id: "c1", from: "2026-11-01" };

test("a data gap is said out loud and a missing mismatch is never a saving", () => {
  render(<MetricsPanel metrics={metrics} scope={scope} />);
  expect(screen.getByText(/Məlumat çatışmazlığı: 2 paketdə/)).toBeInTheDocument();
  expect(screen.getByText("Sübutla ölçülən fərq yoxdur.")).toBeInTheDocument();
  expect(screen.queryByText(/qənaət:/i)).toBeNull();
});

test("currencies stay separate and every figure keeps the scope in its link", () => {
  render(<MetricsPanel metrics={metrics} scope={scope} />);
  const links = screen.getAllByRole("link").map((a) => a.getAttribute("href"));
  expect(screen.getByText(/12\.000,00/)).toBeInTheDocument();
  expect(screen.getByText(/500,00/)).toBeInTheDocument();
  expect(
    links
      .filter((h) => h?.startsWith("/packages"))
      .every((h) => h!.includes("customer_id=c1") && h!.includes("from=2026-11-01")),
  ).toBe(true);
});

test("without metrics the panel says so instead of showing zeros", () => {
  render(<MetricsPanel metrics={undefined} scope={{}} />);
  expect(screen.getByText("Bu rejimdə ətraflı göstəricilər hesablanmır.")).toBeInTheDocument();
});

test("approver summary: queue, ready amount, and 'not a loss' note on blocked value", () => {
  render(<RoleSummary kind="approver" dashboard={dashboard} scope={{}} />);
  const region = screen.getByRole("region", { name: "Təsdiq üçün" });
  expect(within(region).getByText(/Bu itki deyil/)).toBeInTheDocument();
  expect(within(region).getByText("Ölçülməyib")).toBeInTheDocument();
});

test("operator summary links to my open packages with my id", () => {
  render(<RoleSummary kind="operator" dashboard={dashboard} scope={{}} meId="u-1" />);
  const link = screen.getByRole("link", { name: /Mənə aid/ });
  expect(link.getAttribute("href")).toContain("owner_id=u-1");
});
