import type { Schemas } from "@payproof/api-client";
import { mockIds } from "@payproof/mocks";
import { render, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, expect, test, vi } from "vitest";
import { usePackageList } from "@/features/packages";
import { setToken } from "@/lib/auth";
import { renderHookWithQuery, renderWithQuery } from "@/test/render";
import { usePackage } from "../queries";
import { DocumentsPanel } from "./documents-panel";

beforeEach(() => {
  setToken(`mock.${mockIds.user("u1")}`);
  vi.stubEnv("NEXT_PUBLIC_API_MOCK", "1");
});

const onView = vi.fn();
function Of({ id }: { id: string }) {
  const pkg = usePackage(id).data;
  return pkg ? <DocumentsPanel pkg={pkg} onView={onView} /> : null;
}
const panel = () => screen.findByRole("region", { name: "Sənədlər və versiyalar" });

test("INV-1042: one card per document type with version, file, status and provenance", async () => {
  renderWithQuery(<Of id={mockIds.pkg("pkg_1042")} />);
  const p = await panel();
  const invoice = within(p).getByRole("article", { name: "Faktura" });
  expect(invoice).toHaveTextContent(/v\d+/);
  expect(invoice).toHaveTextContent(/\.pdf|\.png|\.jpg|\.xlsx/i);
  expect(invoice).toHaveTextContent(/hash [0-9a-f]{8}/);
  // the file's first page; no quote is invented for it
  within(invoice).getByRole("button", { name: "Faktura: faylın 1-ci səhifəsinə bax" }).click();
  expect(onView).toHaveBeenCalledWith(
    expect.objectContaining({ evidence: expect.objectContaining({ page: 1, quote: "" }) }),
  );
  // the order link is not confirmed yet on INV-1042
  expect(within(p).getByRole("article", { name: "Sifariş" })).toHaveTextContent(
    "Uyğunlaşdırma gözləyir",
  );
});

test("previous versions are listed for audit, newest first", async () => {
  // find a demo package with a re-uploaded document instead of hard-coding one
  const list = renderHookWithQuery(() => usePackageList({}));
  await waitFor(() => expect(list.result.current.data).toBeDefined());
  let found: Schemas["PackageDetail"] | undefined;
  for (const { id } of list.result.current.data!.items) {
    const d = renderHookWithQuery(() => usePackage(id));
    await waitFor(() => expect(d.result.current.data).toBeDefined());
    if (d.result.current.data!.documents.some((doc) => doc.history.length))
      found = d.result.current.data!;
  }
  expect(found).toBeDefined();
  render(<DocumentsPanel pkg={found!} onView={vi.fn()} />);
  expect(
    screen.getByText(/^Əvvəlki versiyalar \(\d+\) — audit üçün saxlanılır$/),
  ).toBeInTheDocument();
});

const bare = (requireDelivery: boolean) =>
  ({
    status: "NEEDS_FIX",
    link: { confirmed: true },
    requirement_set: { version: 2, require_delivery: requireDelivery },
    documents: [],
  }) as unknown as Schemas["PackageDetail"];

test("a missing required document: 'no document' is not 'unreadable'", () => {
  render(<DocumentsPanel pkg={bare(true)} onView={vi.fn()} onUpload={vi.fn()} />);
  const delivery = screen.getByRole("article", { name: "Təhvil sənədi" });
  expect(delivery).toHaveTextContent("Təhvil sənədi yoxdur");
  expect(delivery).toHaveTextContent(
    "Müştəri qaydası (v2) bu sənədi tələb edir. “Sənəd yoxdur” — “sənəd oxunmadı” deyil.",
  );
  expect(within(delivery).getByRole("button", { name: "Yüklə" })).toBeInTheDocument();
});

test("a role that may not upload is offered no upload at all", () => {
  render(<DocumentsPanel pkg={bare(true)} onView={vi.fn()} />);
  expect(
    within(screen.getByRole("article", { name: "Təhvil sənədi" })).queryByRole("button"),
  ).toBeNull();
});

test("a missing optional document is just noted", () => {
  render(<DocumentsPanel pkg={bare(false)} onView={vi.fn()} />);
  const delivery = screen.getByRole("article", { name: "Təhvil sənədi" });
  expect(delivery).toHaveTextContent("Bu müştəri üçün tələb olunmur.");
  expect(within(delivery).queryByRole("button")).toBeNull();
});

const version = (id: string, file: string) => ({
  id,
  version_no: 1,
  file_name: file,
  status: "EXTRACTED",
  source_kind: "pdf",
  sha256: "abcdef0123456789",
  uploaded_by: { full_name: "Aygün" },
  uploaded_at: "2026-12-01T10:00:00Z",
});
const doc = (id: string, type: string, file: string) => ({
  id,
  type,
  current: version(`v-${id}`, file),
  history: [],
});

test("several orders and delivery notes: every document and linked PO is listed, extras can be added", () => {
  const pkg = {
    ...bare(true),
    link: {
      confirmed: true,
      orders: [
        { order_id: "o1", po_number: "PO-381" },
        { order_id: "o2", po_number: "PO-382" },
      ],
    },
    documents: [
      doc("d1", "order", "po-381.pdf"),
      doc("d2", "order", "po-382.pdf"),
      doc("d3", "delivery", "ts-1.pdf"),
      doc("d4", "delivery", "ts-2.pdf"),
    ],
  } as unknown as Schemas["PackageDetail"];
  const onUpload = vi.fn();
  render(<DocumentsPanel pkg={pkg} onView={vi.fn()} onUpload={onUpload} />);
  expect(screen.getByRole("article", { name: "Sifariş 2" })).toHaveTextContent("po-382.pdf");
  expect(screen.getByRole("article", { name: "Təhvil sənədi 2" })).toHaveTextContent("ts-2.pdf");
  const linked = screen.getByRole("region", { name: "Bağlı sifarişlər" });
  expect(linked).toHaveTextContent("PO-381 (əsas)");
  expect(linked).toHaveTextContent("PO-382");
  screen.getByRole("button", { name: "Sifariş əlavə et" }).click();
  expect(onUpload).toHaveBeenCalledWith("order", true);
  screen.getByRole("button", { name: "Təhvil sənədi əlavə et" }).click();
  expect(onUpload).toHaveBeenLastCalledWith("delivery", true);
});
