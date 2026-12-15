import type { Schemas } from "@payproof/api-client";
import { mockIds } from "@payproof/mocks";
import { waitFor } from "@testing-library/react";
import { beforeEach, expect, test } from "vitest";
import { setToken } from "@/lib/auth";
import { renderHookWithQuery } from "@/test/render";
import { usePackage } from "./queries";
import { computedDifference, groupChecks, pageQuotes, rowsForCheck, sourceOf } from "./review";

beforeEach(() => setToken(`mock.${mockIds.user("u1")}`));

async function load(slug: string): Promise<Schemas["PackageDetail"]> {
  const { result } = renderHookWithQuery(() => usePackage(mockIds.pkg(slug)));
  await waitFor(() => expect(result.current.data).toBeDefined());
  return result.current.data!;
}
const check = (pkg: Schemas["PackageDetail"], rule: string) =>
  pkg.checks.find((c) => c.rule_id === rule)!;

test("INV-1044: the price issue brings the disputed row with every document's value", async () => {
  const pkg = await load("pkg_1044");
  const { issues, rest } = groupChecks(pkg);
  expect(issues.map((c) => c.rule_id)).toEqual(["R-005"]);
  expect(rest).toHaveLength(8);
  const [row, ...more] = rowsForCheck(pkg, check(pkg, "R-005"));
  expect(more).toHaveLength(0);
  expect(row!.key).toBe("lines[KY-10].unit_price");
  expect([row!.invoice.value, row!.order.value, row!.delivery.value]).toEqual([
    "110.00",
    "100.00",
    null,
  ]);
  expect(computedDifference(check(pkg, "R-005"))).toEqual({ amount: "500.00", currency: "AZN" });
});

test("INV-1042: FAIL before UNKNOWN; a document rule has no field rows", async () => {
  const pkg = await load("pkg_1042");
  const { issues } = groupChecks(pkg);
  expect(issues.map((c) => c.outcome)).toEqual(["FAIL", "FAIL", "UNKNOWN"]);
  expect(rowsForCheck(pkg, check(pkg, "R-001")).map((r) => r.key)).toEqual(["po_ref"]);
  expect(rowsForCheck(pkg, check(pkg, "R-007"))).toEqual([]);
  expect(computedDifference(check(pkg, "R-001"))).toBeNull();
});

test("a source is found by version, and a page lists only what was read from it", async () => {
  const pkg = await load("pkg_1044");
  const invoice = pkg.documents.find((d) => d.type === "invoice")!.current;
  expect(sourceOf(pkg, invoice.id)).toMatchObject({ current: true, doc: { type: "invoice" } });
  expect(sourceOf(pkg, "nope")).toBeUndefined();
  const quotes = pageQuotes(pkg, invoice.id, 1);
  expect(quotes).toContain("Sifariş №: PO-388");
  expect(quotes).toContain("Yekun: 6.900,00 AZN");
  expect(new Set(quotes).size).toBe(quotes.length);
  expect(pageQuotes(pkg, invoice.id, 2)).toEqual([]);
});
