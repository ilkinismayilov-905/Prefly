import type { Schemas } from "@payproof/api-client";
import { searchText } from "@payproof/api-client/i18n";
import { expect, test } from "vitest";
import { describePackage, matchCustomers } from "./describe";

const pkg = (over: Record<string, unknown>) =>
  ({
    id: "00000000-0000-0000-0000-aaaaaabbbbbb",
    invoice_number: "INV-1",
    invoice_date: null,
    po_ref: null,
    version: 1,
    customer: { id: "c1", name: "Kontür MMC" },
    ...over,
  }) as unknown as Schemas["PackageListItem"];

test("same invoice number: detail tells packages apart", () => {
  const a = describePackage(pkg({}));
  const b = describePackage(
    pkg({ id: "x-ffffff", version: 3, customer: { id: "c2", name: "Digər MMC" } }),
  );
  expect(a.title).toBe(b.title);
  expect(a.detail).not.toBe(b.detail);
  expect(a.detail).toContain("Kontür MMC");
  expect(a.detail).toContain(searchText.version(1));
  expect(a.detail).toContain("aaabbbbbb".slice(-6));
});

test("processing item has a placeholder title", () => {
  expect(describePackage(pkg({ invoice_number: null })).title).toBe(searchText.processing);
});

test("matchCustomers ignores case and diacritics, max 5", () => {
  const list = Array.from({ length: 7 }, (_, i) => ({ id: `${i}`, name: `Kontür ${i}` }));
  expect(matchCustomers([{ id: "1", name: "Kontür MMC" }], "kontur")).toHaveLength(1);
  expect(matchCustomers(list, "KONTUR")).toHaveLength(5);
});
