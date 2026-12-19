import { expect, test } from "vitest";
import { dashboardQuery, drilldownHref, insightKind, mismatchNote } from "./insights";

const C1 = "0193a000-0000-7000-8001-000000000001";
const U1 = "0193a000-0000-7000-8002-000000000001";

test("the dashboard query carries exactly the scope filters", () => {
  expect(
    dashboardQuery({ view: "open", customer_id: C1, owner_id: U1, from: "2026-11-01" }),
  ).toEqual({ customer_id: C1, owner_id: U1, from: "2026-11-01" });
  expect(dashboardQuery({ view: "open", issue: "R-005", sort: "total" })).toEqual({});
});

test("every metric opens the registry with the same scope", () => {
  const scope = { customer_id: C1, owner_id: U1, from: "2026-11-01", to: "2026-11-30" };
  expect(
    drilldownHref(scope, { status: ["NEEDS_FIX", "NEEDS_REVIEW"], sort: "-problem_age" }),
  ).toBe(
    `/packages?status=NEEDS_FIX,NEEDS_REVIEW&customer_id=${C1}&owner_id=${U1}&from=2026-11-01&to=2026-11-30&sort=-problem_age`,
  );
  expect(drilldownHref({}, { status: ["EXPORTED"] })).toBe("/packages?status=EXPORTED");
  // no scope and no extra filter: the whole registry
  expect(drilldownHref({}, {})).toBe("/packages");
});

test("a scope narrower than the metric never leaks a stale value", () => {
  // the metric's own customer replaces the screen's customer filter (problem customers row)
  expect(drilldownHref({ customer_id: C1 }, { customer_id: "other", status: ["NEEDS_FIX"] })).toBe(
    "/packages?status=NEEDS_FIX&customer_id=other",
  );
});

test("the role decides the summary: approver > operator > auditor", () => {
  expect(insightKind("approver")).toBe("approver");
  expect(insightKind("operator")).toBe("operator");
  expect(insightKind("admin")).toBe("operator");
  expect(insightKind("readonly")).toBe("auditor");
  expect(insightKind(undefined)).toBe("operator");
});

test("the mismatch note says unmeasured, never a saving", () => {
  expect(mismatchNote({ unmeasured_package_count: 0, data_gap: false })).toBe("measured");
  expect(mismatchNote({ unmeasured_package_count: 2, data_gap: true })).toBe("gap");
});
