import type { Schemas } from "@payproof/api-client";
import { expect, test } from "vitest";
import { exceedsReceived, isOverAllocated } from "./allocation";

const line = (o: Partial<Schemas["AllocationLine"]>): Schemas["AllocationLine"] => ({
  order_id: "o1",
  po_number: "PO-381",
  order_line_id: "l1",
  product_code: "KY-10",
  unit: "kq",
  ordered: "450.000",
  received: "450.000",
  previously_invoiced: "0.000",
  currently_allocated: "450.000",
  remaining: "0.000",
  ...o,
});

test("over-allocation follows the sign of the remaining quantity, exactly", () => {
  expect(isOverAllocated(line({}))).toBe(false);
  expect(isOverAllocated(line({ remaining: "-0.001" }))).toBe(true);
  expect(isOverAllocated(line({ remaining: "12.500" }))).toBe(false);
});

test("billing more than was received is contradictory; equal is fine", () => {
  expect(exceedsReceived(line({}))).toBe(false);
  expect(exceedsReceived(line({ previously_invoiced: "0.001" }))).toBe(true);
  expect(
    exceedsReceived(line({ received: "1000000000000.000", currently_allocated: "1.000" })),
  ).toBe(false);
});

test("a non-quantity string is refused, not guessed", () => {
  expect(() => isOverAllocated(line({ remaining: "1,5" }))).toThrow();
});
