import { mockIds } from "@payproof/mocks";
import { render, screen, within } from "@testing-library/react";
import { expect, test } from "vitest";
import { RiskFlagsPanel } from "./risk-flags-panel";

const approval = (valid: boolean) => ({
  package: { id: "0193a000-0000-7000-8002-000000001042", invoice_number: "INV-1042" },
  version: 2,
  approver: { id: mockIds.user("u2"), full_name: "T", title: "", role: "approver" as const },
  approved_at: "2026-11-03T05:12:00Z",
  total: { amount: "10.00", currency: "AZN" as const },
  valid,
  exported: false,
});

test("risk flags exist only with evidence and link to the list behind them", () => {
  render(
    <RiskFlagsPanel
      ruleCounts={[
        { rule_id: "R-001", fail: 2, unknown: 1 },
        { rule_id: "R-002", fail: 0, unknown: 0 },
      ]}
      approvals={[approval(false), approval(true)]}
    />,
  );
  const risks = screen.getByRole("region", { name: "Əsaslandırılmış risk işarələri" });
  expect(within(risks).getAllByRole("link")).toHaveLength(2);
  expect(within(risks).getByRole("link", { name: "R-001: 2 uyğunsuz, 1 naməlum" })).toHaveAttribute(
    "href",
    "/packages?issue=R-001",
  );
  expect(
    within(risks).getByRole("link", { name: "INV-1042 · v2 təsdiqi etibarsızlaşıb" }),
  ).toHaveAttribute("href", "/packages/0193a000-0000-7000-8002-000000001042");
});

test("nothing to flag says so instead of showing zeros", () => {
  render(
    <RiskFlagsPanel ruleCounts={[{ rule_id: "R-001", fail: 0, unknown: 0 }]} approvals={[]} />,
  );
  expect(screen.getByText("Risk işarəsi yoxdur.")).toBeVisible();
  expect(screen.queryByRole("link")).toBeNull();
});
