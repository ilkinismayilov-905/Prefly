import { expect, test } from "vitest";
import { fullListHref, queueQuery, queueSearch, queueState, viewCount } from "./queue";

const sp = (s: string) => new URLSearchParams(s);
const C1 = "0193a000-0000-7000-8001-000000000001";

test("the default view follows the role; unknown views fall back", () => {
  expect(queueState(sp(""), false).view).toBe("open");
  expect(queueState(sp(""), true).view).toBe("approval");
  expect(queueState(sp("view=paid"), false).view).toBe("open");
});

test("untrusted filters are dropped; a rule filter only where blockers exist", () => {
  expect(queueState(sp(`view=fix&customer_id=${C1}&issue=R-005`), false)).toEqual({
    view: "fix",
    customer_id: C1,
    issue: "R-005",
  });
  expect(queueState(sp("view=approval&issue=R-005&customer_id=nope"), false)).toEqual({
    view: "approval",
  });
});

test("state ↔ URL ↔ API query", () => {
  const state = queueState(sp(`view=open&customer_id=${C1}&sort=total`), false);
  expect(queueSearch(state)).toBe(`?view=open&customer_id=${C1}&sort=total`);
  expect(queueQuery(state)).toEqual({
    status: ["NEEDS_FIX", "NEEDS_REVIEW"],
    sort: "total",
    limit: 25,
    customer_id: C1,
  });
  expect(queueQuery({ view: "fix" }).sort).toBe("-problem_age");
  expect(fullListHref({ view: "open", issue: "R-001" })).toBe(
    "/packages?status=NEEDS_FIX,NEEDS_REVIEW&issue=R-001",
  );
});

test("period, customer and owner are validated and kept in every URL and query", () => {
  const state = queueState(
    sp(`view=fix&customer_id=${C1}&owner_id=${C1}&from=2026-02-01&to=2026-01-01`),
    false,
  );
  expect(state).toEqual({ view: "fix", customer_id: C1, owner_id: C1, from: "2026-02-01" }); // `to` before `from` is dropped
  expect(queueSearch(state)).toBe(`?view=fix&customer_id=${C1}&owner_id=${C1}&from=2026-02-01`);
  expect(queueQuery(state)).toMatchObject({ customer_id: C1, owner_id: C1, from: "2026-02-01" });
  expect(fullListHref(state)).toBe(
    `/packages?status=NEEDS_FIX&customer_id=${C1}&owner_id=${C1}&from=2026-02-01`,
  );
  expect(queueState(sp("view=fix&owner_id=x&from=2026-13-45"), false)).toEqual({ view: "fix" });
});

test("a view counts the packages of its statuses", () => {
  const counts = {
    PROCESSING: 1,
    NEEDS_REVIEW: 4,
    NEEDS_FIX: 3,
    READY_FOR_APPROVAL: 2,
    APPROVED_READY: 1,
    EXPORTED: 2,
  };
  expect(viewCount("open", counts)).toBe(7);
  expect(viewCount("approval", counts)).toBe(2);
});
