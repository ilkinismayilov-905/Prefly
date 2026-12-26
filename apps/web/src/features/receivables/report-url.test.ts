import { expect, test } from "vitest";
import { reportFilters, reportQuery, reportSearch } from "./report-url";

const sp = (s: string) => new URLSearchParams(s);
const C1 = "0193a000-0000-7000-8001-000000000001";

test("untrusted URL values are dropped", () => {
  expect(reportFilters(sp(`customer_id=${C1}&currency=AZN&from=2026-07-01&to=2026-07-31`))).toEqual(
    { customer_id: C1, currency: "AZN", from: "2026-07-01", to: "2026-07-31" },
  );
  expect(reportFilters(sp("customer_id=x&currency=EUR&from=2026-13-40&to=nope"))).toEqual({});
  // a range that ends before it starts is not sent
  expect(reportFilters(sp("from=2026-07-31&to=2026-07-01"))).toEqual({ from: "2026-07-31" });
});

test("state ↔ URL ↔ API query keep the same filters", () => {
  const f = reportFilters(sp(`currency=USD&from=2026-07-01&cursor=abc`));
  expect(reportSearch(f)).toBe("?currency=USD&from=2026-07-01&cursor=abc");
  expect(reportQuery(f)).toEqual({ currency: "USD", from: "2026-07-01", cursor: "abc", limit: 25 });
  expect(reportSearch({})).toBe("");
});

test("the CSV query has the filters but no paging", () => {
  const f = reportFilters(sp(`customer_id=${C1}&cursor=abc`));
  expect(reportQuery(f, { csv: true })).toEqual({ customer_id: C1, format: "csv" });
});
