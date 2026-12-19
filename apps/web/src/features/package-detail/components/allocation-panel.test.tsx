import type { Schemas } from "@payproof/api-client";
import { mockIds } from "@payproof/mocks";
import { server } from "@payproof/mocks/node";
import { http, HttpResponse } from "msw";
import { screen, within } from "@testing-library/react";
import { beforeEach, expect, test } from "vitest";
import { setToken } from "@/lib/auth";
import { renderWithQuery } from "@/test/render";
import { AllocationPanel } from "./allocation-panel";

const pkg = {
  id: mockIds.pkg("pkg_1042"),
  link: { orders: [] },
  fields: [
    {
      document_version_id: "v1",
      field_path: "delivery.note_number",
      value: "TS-77",
      raw_value: "TS-77",
    },
  ],
  documents: [{ type: "delivery", current: { id: "v1", file_name: "ts.pdf" }, history: [] }],
} as unknown as Schemas["PackageDetail"];

beforeEach(() => setToken(`mock.${mockIds.user("u1")}`));

const line = (code: string, remaining: string) => ({
  order_id: "o1",
  po_number: "PO-381",
  order_line_id: `l-${code}`,
  product_code: code,
  unit: "kq",
  ordered: "450.000",
  received: "400.000",
  previously_invoiced: "100.000",
  currently_allocated: "400.000",
  remaining,
});

test("per-line columns, formatted quantities, over-allocation flagged in words, no edit controls", async () => {
  server.use(
    http.get("*/v1/packages/:id/allocations", () =>
      HttpResponse.json({
        package_version: 3,
        lines: [line("KY-10", "-50.000"), line("SM-5", "0.000")],
      }),
    ),
  );
  renderWithQuery(<AllocationPanel pkg={pkg} />);
  const table = await screen.findByRole("table", { name: /sətir üzrə|Hər sifariş sətrinin/ });
  for (const h of [
    "Sifariş №",
    "Sifariş miqdarı",
    "Qəbul",
    "Əvvəl fakturalanıb",
    "Bu paketdə",
    "Qalıq",
  ])
    expect(within(table).getByRole("columnheader", { name: h })).toBeInTheDocument();
  const over = within(table).getByRole("row", { name: /KY-10/ });
  expect(over).toHaveTextContent("450 kq");
  expect(over).toHaveTextContent("Sifarişdən artıq bölünüb");
  expect(within(table).getByRole("row", { name: /SM-5/ })).not.toHaveTextContent("artıq");
  expect(screen.getByText(/Bölgü yalnız oxunur/)).toBeInTheDocument();
  expect(screen.queryByRole("textbox")).toBeNull();
});

test("no confirmed order: an empty note, not an empty table", async () => {
  server.use(
    http.get("*/v1/packages/:id/allocations", () =>
      HttpResponse.json({ package_version: 1, lines: [] }),
    ),
  );
  renderWithQuery(<AllocationPanel pkg={pkg} />);
  expect(await screen.findByText(/sifariş əlaqəsi təsdiqlənməyib/)).toBeInTheDocument();
});

test("a split that bills more than was received is called contradictory and names the delivery notes", async () => {
  server.use(
    http.get("*/v1/packages/:id/allocations", () =>
      HttpResponse.json({
        package_version: 2,
        // 100 invoiced before + 400 now > 450 received
        lines: [{ ...line("KY-10", "0.000"), received: "450.000" }],
      }),
    ),
  );
  renderWithQuery(<AllocationPanel pkg={pkg} />);
  const alert = await screen.findByRole("alert");
  expect(alert).toHaveTextContent("Ziddiyyətli bölgü");
  expect(alert).toHaveTextContent("PO-381 · KY-10");
  expect(alert).toHaveTextContent("Təhvil № TS-77");
});
