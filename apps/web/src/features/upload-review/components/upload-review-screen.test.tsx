import type { Schemas } from "@payproof/api-client";
import { mockIds } from "@payproof/mocks";
import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, test, vi } from "vitest";
import { setToken } from "@/lib/auth";
import { renderWithQuery } from "@/test/render";
import { UploadReviewScreen } from "./upload-review-screen";

// multipart cannot run in jsdom (see new-package.test.ts): the requests are stubbed here
const req = vi.hoisted(() => ({
  create: vi.fn(),
  add: vi.fn(),
  classify: vi.fn(),
  confirm: vi.fn(),
  follow: vi.fn(),
}));
vi.mock("../intake-api", async (orig) => ({
  ...(await orig<typeof import("../intake-api")>()),
  createSession: req.create,
  addFiles: req.add,
}));
vi.mock("../proposal-api", () => ({
  classify: req.classify,
  getProposal: req.classify,
  setKind: vi.fn(),
}));
vi.mock("../confirm-api", async (orig) => ({
  ...(await orig<typeof import("../confirm-api")>()),
  confirmGroup: req.confirm,
}));
vi.mock("@/features/packages/new-package", async (orig) => ({
  ...(await orig<typeof import("@/features/packages/new-package")>()),
  follow: req.follow,
}));

const scanned = (id: string, name: string, over: Partial<Schemas["UploadSessionFile"]> = {}) => ({
  id,
  file_name: name,
  size_bytes: 10,
  sha256: "0".repeat(64),
  detected_mime: "application/pdf",
  pages: 1,
  status: "CLEAN" as const,
  reason: null,
  created_at: "2026-12-19T09:00:00Z",
  ...over,
});
const proposal: Schemas["UploadProposal"] = {
  files: [
    {
      file_id: "i1",
      file_name: "INV-1.pdf",
      kind: "INVOICE",
      kind_source: "FILE_NAME",
      suggested_kind: null,
      confidence: null,
      package_id: null,
    },
  ],
  groups: [
    {
      invoice_file_id: "i1",
      links: [],
      invoice_number: "INV-1",
      po_number: null,
      invoice_date: null,
      customer_id: null,
      customer_candidates: [],
      rule_set_version: null,
      missing: [],
      package_id: null,
    },
  ],
  unassigned: [],
};

beforeEach(() => {
  setToken(`mock.${mockIds.user("u1")}`);
  Object.values(req).forEach((f) => f.mockReset());
  req.create.mockResolvedValue({ id: "s1" });
  req.add.mockResolvedValue([
    scanned("i1", "INV-1.pdf"),
    scanned("z1", "a.zip", {
      status: "REJECTED",
      reason: "ARCHIVE_NOT_SUPPORTED",
      detected_mime: null,
    }),
  ]);
  req.classify.mockResolvedValue(proposal);
});

async function chooseFiles() {
  renderWithQuery(<UploadReviewScreen />);
  const files = [new File(["a"], "INV-1.pdf"), new File(["b"], "a.zip")];
  // dropped files are not filtered by the picker's `accept`
  await userEvent
    .setup({ applyAccept: false })
    .upload(await screen.findByLabelText(/Faylları bura atın/), files);
  await screen.findByRole("heading", { name: "Faktura: INV-1.pdf" });
}

test("files are checked, the refused one is flagged and not selectable, the status is announced", async () => {
  await chooseFiles();
  expect(screen.getByRole("status")).toHaveTextContent("2 fayl yoxlandı, 1 fayl qəbul edilmədi.");
  expect(screen.getByText(/Arxiv faylları dəstəklənmir/)).toBeVisible();
  expect(screen.getAllByLabelText(/Sənəd növü/)).toHaveLength(1);
});

test("confirm waits for the customer; a created group links to its package and follows the job", async () => {
  req.confirm.mockResolvedValue({ state: "created", accepted: { job_id: "j1", package_id: "p1" } });
  await chooseFiles();
  const confirm = screen.getByRole("button", { name: "Qrupu təsdiqlə və paketi yarat" });
  expect(confirm).toBeDisabled();
  await waitFor(() =>
    expect(screen.getAllByLabelText("Məsul şəxs")[0]).toHaveDisplayValue(/Aygün/),
  );
  await userEvent.selectOptions(screen.getByLabelText("Müştəri"), "C Restoran Qrupu");
  await userEvent.click(confirm);
  expect(await screen.findByRole("link", { name: "Paketi aç" })).toHaveAttribute(
    "href",
    "/packages/p1",
  );
  expect(req.confirm).toHaveBeenCalledWith(
    "s1",
    "i1",
    expect.objectContaining({ customer: mockIds.customer("c2"), owner: mockIds.user("u1") }),
  );
  expect(req.follow).toHaveBeenCalledWith(expect.anything(), "j1", "p1", "INV-1");
});

test("409 ALREADY_CONFIRMED is explained, not shown as a failure", async () => {
  req.confirm.mockResolvedValue({ state: "already" });
  await chooseFiles();
  await waitFor(() =>
    expect(screen.getAllByLabelText("Məsul şəxs")[0]).toHaveDisplayValue(/Aygün/),
  );
  await userEvent.selectOptions(screen.getByLabelText("Müştəri"), "C Restoran Qrupu");
  await userEvent.click(screen.getByRole("button", { name: "Qrupu təsdiqlə və paketi yarat" }));
  expect(await screen.findByText(/artıq başqa seçimlə təsdiqlənib/)).toBeVisible();
  expect(req.follow).not.toHaveBeenCalled();
});
