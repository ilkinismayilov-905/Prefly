import type { Schemas } from "@payproof/api-client";
import { expect, test } from "vitest";
import { deliveryRefs, documentRef } from "./document-ref";

const doc = (id: string, type: string, file: string) => ({
  id: `d-${id}`,
  type,
  current: { id, file_name: file },
  history: [],
});
const pkg = (orders: { order_id: string; po_number: string }[]) =>
  ({
    link: { order_po: orders[0]?.po_number ?? null, orders },
    fields: [
      {
        document_version_id: "n1",
        field_path: "delivery.note_number",
        value: "TS-77",
        raw_value: "TS-77",
      },
    ],
    documents: [
      doc("o1", "order", "po-a.pdf"),
      doc("n1", "delivery", "ts-a.pdf"),
      doc("n2", "delivery", "ts-b.pdf"),
    ],
  }) as unknown as Schemas["PackageDetail"];

test("a delivery note is named by its number, or by file when none was read", () => {
  const p = pkg([{ order_id: "x", po_number: "PO-381" }]);
  expect(documentRef(p, "n1")).toBe("Təhvil № TS-77");
  expect(documentRef(p, "n2")).toBe("ts-b.pdf");
  expect(deliveryRefs(p)).toEqual(["Təhvil № TS-77", "ts-b.pdf"]);
});

test("one linked order is its PO; with several the file name tells them apart", () => {
  expect(documentRef(pkg([{ order_id: "x", po_number: "PO-381" }]), "o1")).toBe("PO-381");
  expect(
    documentRef(
      pkg([
        { order_id: "x", po_number: "PO-381" },
        { order_id: "y", po_number: "PO-382" },
      ]),
      "o1",
    ),
  ).toBe("po-a.pdf");
  expect(documentRef(pkg([]), "unknown")).toBeUndefined();
});
