import { formatMoney } from "@payproof/api-client/format";
import { mockIds } from "@payproof/mocks";
import { waitFor } from "@testing-library/react";
import { beforeEach, expect, test } from "vitest";
import { useAttentionPackages, usePackageList } from "@/features/packages";
import { setToken } from "@/lib/auth";
import { renderHookWithQuery } from "@/test/render";
import { useDashboard } from "./queries";

beforeEach(() => setToken(`mock.${mockIds.user("u1")}`));

test("dashboard figures from the mock API (acceptance values)", async () => {
  const { result } = renderHookWithQuery(() => useDashboard());
  await waitFor(() => expect(result.current.isSuccess).toBe(true));
  const d = result.current.data!;
  expect(d.open_problem_amounts.map((a) => formatMoney(a.total))).toEqual([
    "29.706,00 AZN",
    "1.800,00 USD",
  ]);
  expect(d.problem_age.average_days).toBe("3.0");
});

test("filters reach the API: the counts equal the filtered list, unfiltered stays whole", async () => {
  const filters = { customer_id: mockIds.customer("c1") };
  const { result } = renderHookWithQuery(() => ({
    all: useDashboard(),
    filtered: useDashboard(filters),
    list: usePackageList({ ...filters, limit: 1 }),
  }));
  await waitFor(() => {
    expect(result.current.all.isSuccess && result.current.filtered.isSuccess).toBe(true);
    expect(result.current.list.isSuccess).toBe(true);
  });
  const { all, filtered, list } = result.current;
  expect(filtered.data!.package_count).toBe(list.data!.total_count);
  expect(filtered.data!.package_count).toBeLessThan(all.data!.package_count);
});

test("attention list: open problems only, longest first, at most 5", async () => {
  const { result } = renderHookWithQuery(() => useAttentionPackages());
  await waitFor(() => expect(result.current.isSuccess).toBe(true));
  const items = result.current.data!;
  expect(items.length).toBeLessThanOrEqual(5);
  expect(items.every((p) => p.status === "NEEDS_FIX" || p.status === "NEEDS_REVIEW")).toBe(true);
  expect(items[0]!.invoice_number).toBe("INV-1042"); // the dashboard's "longest"
});
