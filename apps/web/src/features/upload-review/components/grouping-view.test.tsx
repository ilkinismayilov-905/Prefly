import type { Schemas } from "@payproof/api-client";
import { render, screen, within } from "@testing-library/react";
import { expect, test } from "vitest";
import { GroupingView } from "./grouping-view";

const cf = (id: string, kind: Schemas["UploadDocumentKind"]) => ({
  file_id: id,
  file_name: `${id}.pdf`,
  kind,
  kind_source: null,
  suggested_kind: null,
  confidence: null,
  package_id: null,
});
const group = (id: string, over: Partial<Schemas["UploadProposedGroup"]> = {}) => ({
  invoice_file_id: id,
  links: [],
  invoice_number: null,
  po_number: null,
  invoice_date: null,
  customer_id: null,
  customer_candidates: [],
  rule_set_version: null,
  missing: [],
  package_id: null,
  ...over,
});

test("two invoices stay two groups; an unknown file is listed outside any group", () => {
  render(
    <GroupingView
      proposal={{
        files: [cf("a", "INVOICE"), cf("b", "INVOICE"), cf("c", "UNKNOWN"), cf("d", "ORDER")],
        groups: [
          group("a", {
            invoice_number: "INV-1",
            links: [{ file_id: "d", kind: "ORDER", reason: "PO_NUMBER" }],
          }),
          group("b"),
        ],
        unassigned: [{ file_id: "c", reason: "UNKNOWN_KIND" }],
      }}
    />,
  );
  expect(screen.getAllByRole("heading", { level: 3, name: /^Faktura:/ })).toHaveLength(2);
  expect(screen.getByText(/səssizcə birləşdirilmir/)).toBeVisible();
  expect(screen.getByText("Sifariş: d.pdf (eyni PO nömrəsi)")).toBeVisible();
  expect(screen.getByText("c.pdf: növü naməlumdur")).toBeVisible();
});

test("several customer candidates need a human choice; none is pre-picked", () => {
  const cand = (id: string, name: string) => ({
    customer_id: id,
    name,
    reasons: ["NAME" as const],
  });
  render(
    <GroupingView
      proposal={{
        files: [cf("a", "INVOICE")],
        groups: [group("a", { customer_candidates: [cand("1", "A MMC"), cand("2", "B MMC")] })],
        unassigned: [],
      }}
      renderGroup={(g) => <span>slot {g.invoice_file_id}</span>}
    />,
  );
  const item = screen.getByRole("listitem");
  expect(within(item).getByText(/Bir neçə müştəri uyğun gəlir \(A MMC, B MMC\)/)).toBeVisible();
  expect(within(item).getByText("slot a")).toBeVisible();
});
