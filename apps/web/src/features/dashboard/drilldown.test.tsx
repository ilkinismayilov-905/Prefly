import { unwrap } from "@payproof/api-client";
import { mockIds } from "@payproof/mocks";
import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, test } from "vitest";
import { listParams } from "@/features/packages/url";
import { api } from "@/lib/api";
import { setToken } from "@/lib/auth";
import { ApproverPanel } from "./components/approver-panel";
import { OperatorPanel } from "./components/operator-panel";
import { RiskFlagsPanel } from "./components/risk-flags-panel";
import { BLOCKED_STATUSES, registryHref } from "./drilldown";
import type { DashFilters } from "./filters";

beforeEach(() => setToken(`mock.${mockIds.user("u1")}`));

const query = (href: string) => listParams(new URLSearchParams(href.split("?")[1] ?? ""));
/** How many packages the registry lists for a drilldown link (its own filter parsing, same API). */
const registryTotal = async (href: string) =>
  (await unwrap(api.GET("/v1/packages", { params: { query: { ...query(href), limit: 1 } } })))
    .total_count;
const dashboard = (filters: DashFilters) =>
  unwrap(api.GET("/v1/dashboard", { params: { query: filters } }));

const FILTER_SETS: [string, DashFilters][] = [
  ["no filter", {}],
  ["customer", { customer_id: mockIds.customer("c1") }],
  ["owner", { owner_id: mockIds.user("u1") }],
  ["period", { from: "2026-10-01", to: "2026-11-30" }],
  ["customer + period", { customer_id: mockIds.customer("c1"), from: "2026-01-01" }],
];

describe.each(FILTER_SETS)("every count equals its link's filter — %s", (_name, filters) => {
  test("status counters, the blocked count and the whole company count", async () => {
    const d = await dashboard(filters);
    for (const [status, count] of Object.entries(d.status_counts)) {
      const href = registryHref(filters, { status: [status as keyof typeof d.status_counts] });
      expect(await registryTotal(href), `${status} ${href}`).toBe(count);
    }
    const blocked = d.status_counts.NEEDS_FIX + d.status_counts.NEEDS_REVIEW;
    expect(await registryTotal(registryHref(filters, { status: BLOCKED_STATUSES }))).toBe(blocked);
    expect(await registryTotal(registryHref(filters))).toBe(d.package_count);
  });

  test("risk flags: failing + unknown per rule equals the rule's registry list", async () => {
    const d = await dashboard(filters);
    for (const r of d.rule_counts) {
      const href = registryHref(filters, { issue: r.rule_id });
      expect(await registryTotal(href), `${r.rule_id} ${href}`).toBe(r.fail + r.unknown);
    }
  });
});

describe("the panels' links carry the same filters", () => {
  const filters = { customer_id: mockIds.customer("c1"), from: "2026-01-01", to: "2026-03-31" };

  test("approver queue", () => {
    render(<ApproverPanel readyCount={2} readyAmounts={[]} filters={filters} />);
    const href = screen.getByRole("link", { name: /Təsdiq gözləyən paketlərə bax \(2\)/ });
    expect(query(href.getAttribute("href")!)).toEqual({
      status: ["READY_FOR_APPROVAL"],
      ...filters,
    });
  });

  test("operator links keep period and customer, and the owner is the operator", () => {
    const me = mockIds.user("u1");
    render(<OperatorPanel userId={me} filters={{ ...filters, owner_id: mockIds.user("u2") }} />);
    const href = screen.getByRole("link", { name: "Düzəliş gözləyən paketlər" });
    expect(query(href.getAttribute("href")!)).toEqual({
      status: ["NEEDS_FIX"],
      owner_id: me,
      sort: "-problem_age",
      ...filters,
    });
  });

  test("risk flag per rule", () => {
    render(
      <RiskFlagsPanel
        ruleCounts={[{ rule_id: "R-005", fail: 2, unknown: 1 }]}
        approvals={[]}
        filters={filters}
      />,
    );
    const href = screen.getByRole("link", { name: /R-005: 2 uyğunsuz, 1 naməlum/ });
    expect(query(href.getAttribute("href")!)).toEqual({ issue: "R-005", ...filters });
  });
});
