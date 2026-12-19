import type { Schemas } from "@payproof/api-client";
import { render, screen, within } from "@testing-library/react";
import { expect, test } from "vitest";
import { BlockedPanel } from "./blocked-panel";

type Blocked = Schemas["DashboardMetrics"]["blocked"];
const blocked = (over: Partial<Blocked> = {}): Blocked => ({
  package_count: 3,
  invoice_value: [
    { total: { amount: "12000.00", currency: "AZN" }, package_count: 2 },
    { total: { amount: "3500.50", currency: "USD" }, package_count: 1 },
  ],
  measurable_mismatch: [{ amount: { amount: "250.00", currency: "AZN" }, package_count: 1 }],
  unmeasured_package_count: 2,
  data_gap: true,
  ...over,
});

test("blocked value is kept apart from the evidence-backed mismatch and the gap is named", () => {
  render(<BlockedPanel blocked={blocked()} />);
  const region = screen.getByRole("region", { name: "Bloklanmış paketlər" });
  const rows = within(screen.getByRole("table")).getAllByRole("row").slice(1);
  expect(rows).toHaveLength(2);
  expect(rows[0]).toHaveTextContent("12.000,00 AZN");
  expect(rows[1]).toHaveTextContent("3.500,50 USD");
  expect(within(region).getByRole("heading", { name: "Ölçülə bilən uyğunsuzluq" })).toBeVisible();
  expect(region).toHaveTextContent("250,00 AZN · 1 bloklanmış paket");
  expect(within(region).getByRole("note")).toHaveTextContent(
    /2 paket üçün .* məlumat çatışmazlığı/,
  );
  expect(region).not.toHaveTextContent(/qənaət/i);
});

test("no evidence-backed difference is said in words, not as a zero", () => {
  render(<BlockedPanel blocked={blocked({ measurable_mismatch: [], data_gap: false })} />);
  expect(screen.getByText("Sübutlu fərq yoxdur")).toBeVisible();
  expect(screen.queryByRole("note")).toBeNull();
});

test("no blocked packages gives an empty state", () => {
  render(<BlockedPanel blocked={blocked({ package_count: 0, invoice_value: [] })} />);
  expect(screen.getByText("Bloklanmış paket yoxdur.")).toBeVisible();
  expect(screen.queryByRole("table")).toBeNull();
});
