import type { Schemas } from "@payproof/api-client";
import { mockIds } from "@payproof/mocks";
import { server } from "@payproof/mocks/node";
import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { setToken } from "@/lib/auth";
import { renderWithQuery } from "@/test/render";
import { importKeys } from "../queries";
import { BatchActions } from "./batch-actions";

const saveFile = vi.hoisted(() => vi.fn(() => Promise.resolve()));
vi.mock("@/lib/download", () => ({ saveFile }));

const ID = "00000000-0000-4000-8000-0000000000aa";
const progress = (over: Partial<Schemas["ImportBatchProgress"]> = {}) => ({
  total: 3,
  queued: 1,
  processing: 0,
  ready: 0,
  duplicate: 0,
  needs_review: 0,
  failed: 2,
  cancelled: 0,
  done: 2,
  ...over,
});
const batch = (
  over: Partial<Schemas["ImportBatchProgress"]> = {},
): Schemas["ImportBatchSummary"] => ({
  id: ID,
  source: "UPLOAD",
  customer_id: ID,
  owner_id: ID,
  created_by: ID,
  created_at: "2026-12-19T10:00:00Z",
  state: "PROCESSING",
  progress: progress(over),
});

// multipart cannot run in jsdom (see new-package.test.ts): the batch endpoints are stubbed here
afterEach(() => server.resetHandlers());
beforeEach(() => {
  saveFile.mockClear();
  setToken(`mock.${mockIds.user("u1")}`);
});

test("cancelling unstarted files asks first, then the server's batch replaces the cached one", async () => {
  server.use(
    http.post("*/v1/import-batches/:id/cancel-unstarted", () =>
      HttpResponse.json({
        batch: batch({ queued: 0, cancelled: 1, done: 3 }),
        upload_session_id: null,
        items: [],
      }),
    ),
  );
  const { client } = renderWithQuery(<BatchActions batch={batch()} />);
  await userEvent.click(await screen.findByRole("button", { name: "Başlamayanları ləğv et" }));
  expect(await screen.findByRole("alertdialog")).toHaveTextContent("paket yaradılmayacaq");
  await userEvent.click(screen.getByRole("button", { name: "Bəli, ləğv et" }));
  await waitFor(() =>
    expect(
      client.getQueryData<Schemas["ImportBatch"]>(importKeys.detail(ID))?.batch.progress.cancelled,
    ).toBe(1),
  );
});

test("the CSV error report is the server file, saved as a download", async () => {
  server.use(
    http.get("*/v1/import-batches/:id/error-report", ({ request }) => {
      expect(new URL(request.url).searchParams.get("format")).toBe("csv");
      return new HttpResponse("position,file_name\r\n", {
        headers: { "Content-Type": "text/csv" },
      });
    }),
  );
  renderWithQuery(<BatchActions batch={batch()} />);
  await userEvent.click(await screen.findByRole("button", { name: "Xəta hesabatı (CSV)" }));
  await waitFor(() =>
    expect(saveFile).toHaveBeenCalledWith(expect.stringMatching(/\.csv$/), expect.any(Blob)),
  );
});

test("retry sends the request only when something failed", async () => {
  const retry = vi.fn(() =>
    HttpResponse.json({ batch: batch(), upload_session_id: null, items: [] }),
  );
  server.use(http.post("*/v1/import-batches/:id/retry-failed", retry));
  const { rerender } = renderWithQuery(<BatchActions batch={batch({ failed: 0 })} />);
  const button = await screen.findByRole("button", { name: "Uğursuzları yenidən emal et" });
  expect(button).toHaveAttribute("aria-disabled", "true");
  await userEvent.click(button);
  expect(retry).not.toHaveBeenCalled();
  rerender(<BatchActions batch={batch()} />);
  await userEvent.click(screen.getByRole("button", { name: "Uğursuzları yenidən emal et" }));
  await waitFor(() => expect(retry).toHaveBeenCalledOnce());
});

test("without EDIT_PACKAGE nothing is offered", async () => {
  setToken(`mock.${mockIds.user("u5")}`);
  renderWithQuery(<BatchActions batch={batch()} />);
  await new Promise((r) => setTimeout(r, 100));
  expect(screen.queryByRole("button")).not.toBeInTheDocument();
});
