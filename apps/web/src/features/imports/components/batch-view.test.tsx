import type { Schemas } from "@payproof/api-client";
import { render, screen, within } from "@testing-library/react";
import { expect, test } from "vitest";
import { BatchView, reasonLabel } from "./batch-view";

const item = (
  n: number,
  over: Partial<Schemas["ImportBatchItem"]>,
): Schemas["ImportBatchItem"] => ({
  id: `00000000-0000-4000-8000-00000000000${n}`,
  file_name: `f${n}.pdf`,
  archive_name: null,
  size_bytes: 10,
  sha256: "a".repeat(64),
  status: "READY",
  reason: null,
  package_id: null,
  ...over,
});
const batch = (items: Schemas["ImportBatchItem"][]): Schemas["ImportBatch"] => ({
  batch: {
    id: "00000000-0000-4000-8000-0000000000aa",
    source: "UPLOAD",
    customer_id: "00000000-0000-4000-8000-0000000000bb",
    owner_id: "00000000-0000-4000-8000-0000000000cc",
    created_by: "00000000-0000-4000-8000-0000000000dd",
    created_at: "2026-12-19T10:00:00Z",
    state: "PROCESSING",
    progress: {
      total: 7,
      queued: 1,
      processing: 1,
      ready: 2,
      duplicate: 1,
      needs_review: 1,
      failed: 1,
      cancelled: 0,
      done: 5,
    },
  },
  upload_session_id: null,
  items,
});

test("shows the server counters, never approval wording, and a reason per problem row", () => {
  const pkg = "00000000-0000-4000-8000-0000000000ee";
  render(
    <BatchView
      data={batch([
        item(1, { package_id: pkg }),
        item(2, { status: "DUPLICATE", reason: "DUPLICATE_INVOICE" }),
        item(3, { status: "FAILED", reason: "PROCESSING_ERROR", archive_name: "mart.zip" }),
        item(4, { status: "FAILED", reason: "ENCRYPTED" }),
      ])}
    />,
  );
  const counters = screen.getByRole("region", { name: "İdxal nəticələri" });
  expect(within(counters).getByText("Dublikat").previousSibling).toHaveTextContent("1");
  expect(within(counters).getByText("Növbədə").previousSibling).toHaveTextContent("1");
  expect(screen.getByText("5 / 7 fayl işlənib")).toBeInTheDocument();
  expect(screen.getByText(/təsdiqləmir və ixrac etmir/)).toBeInTheDocument();
  const rows = within(screen.getByRole("table", { name: "İdxal edilən fayllar" })).getAllByRole(
    "row",
  );
  expect(rows).toHaveLength(5);
  expect(within(rows[1]!).getByRole("link", { name: "Paketi aç" })).toHaveAttribute(
    "href",
    `/packages/${pkg}`,
  );
  expect(rows[2]).toHaveTextContent("Bu faktura artıq paketdədir");
  expect(rows[3]).toHaveTextContent("mart.zip arxivindən");
  expect(rows[4]).toHaveTextContent("Fayl parolla qorunur.");
});

test("a reason falls back to the code when it is unknown", () => {
  expect(reasonLabel(null)).toBe("—");
  expect(reasonLabel("NEW_CODE" as never)).toBe("NEW_CODE");
});
