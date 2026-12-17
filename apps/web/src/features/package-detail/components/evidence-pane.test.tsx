import type { Schemas } from "@payproof/api-client";
import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import { renderWithQuery as render } from "@/test/render";
import { EvidencePane, type SourceSelection } from "./evidence-pane";

const version = (id: string, n: number) =>
  ({
    id,
    version_no: n,
    file_name: `INV_v${n}.pdf`,
    source_kind: "pdf",
  }) as Schemas["DocumentVersion"];
const pkg = {
  customer: { name: "C" },
  documents: [
    { id: "d1", type: "invoice", current: version("v2", 2), history: [version("v1", 1)] },
  ],
  fields: [],
  checks: [],
  comparison: { rows: [] },
} as unknown as Schemas["PackageDetail"];
const sel = (id: string): SourceSelection => ({
  evidence: { document_version_id: id, page: 1, quote: "q", bbox: null },
  label: "PO",
});

const zoomIn = () => screen.getByRole("button", { name: "Böyüt" });
const zoomOut = () => screen.getByRole("button", { name: "Kiçilt" });

test("zoom steps through 75-200 and disables at the ends", async () => {
  render(<EvidencePane pkg={pkg} selection={sel("v2")} onOpenFull={vi.fn()} />);
  await userEvent.click(zoomIn());
  expect(screen.getByRole("button", { name: "Miqyas 125%" })).toHaveTextContent("125%");
  await userEvent.click(zoomOut());
  expect(screen.getByRole("button", { name: "Miqyas 100%" })).toBeInTheDocument();
  await userEvent.click(zoomOut());
  expect(zoomOut()).toBeDisabled();
  await userEvent.click(screen.getByRole("button", { name: "Miqyas 75%" }));
  for (let i = 0; i < 4; i++) await userEvent.click(zoomIn());
  expect(screen.getByRole("button", { name: "Miqyas 200%" })).toBeInTheDocument();
  expect(zoomIn()).toBeDisabled();
});

test("another selection resets the zoom to 100%", async () => {
  const { rerender } = render(
    <EvidencePane pkg={pkg} selection={sel("v2")} onOpenFull={vi.fn()} />,
  );
  await userEvent.click(zoomIn());
  rerender(<EvidencePane pkg={pkg} selection={sel("v1")} onOpenFull={vi.fn()} />);
  expect(screen.getByRole("button", { name: "Miqyas 100%" })).toBeInTheDocument();
});

test("the return button exists only with onReturn and calls it", async () => {
  const onReturn = vi.fn();
  const { rerender } = render(
    <EvidencePane pkg={pkg} selection={sel("v2")} onOpenFull={vi.fn()} />,
  );
  expect(screen.queryByRole("button", { name: "Sahəyə qayıt" })).toBeNull();
  rerender(
    <EvidencePane pkg={pkg} selection={sel("v2")} onOpenFull={vi.fn()} onReturn={onReturn} />,
  );
  await userEvent.click(screen.getByRole("button", { name: "Sahəyə qayıt" }));
  expect(onReturn).toHaveBeenCalledOnce();
});
