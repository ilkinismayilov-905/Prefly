import type { Schemas } from "@payproof/api-client";
import { mockIds } from "@payproof/mocks";
import { server } from "@payproof/mocks/node";
import { screen, waitFor } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { setToken } from "@/lib/auth";
import { renderHookWithQuery, renderWithQuery } from "@/test/render";
import { useImportBatch } from "../use-import-batch";
import { ImportDetailScreen } from "./import-detail-screen";

const ID = "00000000-0000-4000-8000-0000000000aa";
const body = (queued: number, ready: number): Schemas["ImportBatch"] => ({
  batch: {
    id: ID,
    source: "UPLOAD",
    customer_id: ID,
    owner_id: ID,
    created_by: ID,
    created_at: "2026-12-19T10:00:00Z",
    state: queued ? "PROCESSING" : "COMPLETED",
    progress: {
      total: 2,
      queued,
      processing: 0,
      ready,
      duplicate: 0,
      needs_review: 0,
      failed: 0,
      cancelled: 0,
      done: ready,
    },
  },
  upload_session_id: null,
  items: [],
});

beforeEach(() => setToken(`mock.${mockIds.user("u1")}`));
afterEach(() => server.resetHandlers());

test("polls while items are open, then stops once settled", async () => {
  const replies = [body(2, 0), body(1, 1), body(0, 2)];
  const get = vi.fn(() => HttpResponse.json(replies[Math.min(get.mock.calls.length - 1, 2)]));
  server.use(http.get("*/v1/import-batches/:id", get));
  const { result } = renderHookWithQuery(() => useImportBatch(ID, 10));
  await waitFor(() => expect(result.current.data?.batch.progress.ready).toBe(2));
  const calls = get.mock.calls.length;
  await new Promise((r) => setTimeout(r, 80));
  expect(get).toHaveBeenCalledTimes(calls);
});

test("a reload restores the batch from the server and announces the state politely", async () => {
  server.use(http.get("*/v1/import-batches/:id", () => HttpResponse.json(body(1, 1))));
  renderWithQuery(<ImportDetailScreen id={ID} />);
  const status = await screen.findByText("İdxal davam edir: 1 fayl hələ işlənməyib.");
  expect(status).toHaveAttribute("role", "status");
  expect(status).toHaveAttribute("aria-live", "polite");
  expect(screen.getByRole("link", { name: "Bütün idxallar" })).toHaveAttribute("href", "/imports");
});

test("an unknown batch says so instead of an error banner", async () => {
  renderWithQuery(<ImportDetailScreen id={ID} />);
  expect(await screen.findByText("İdxal tapılmadı")).toBeInTheDocument();
});
