import type { Schemas } from "@payproof/api-client";
import { mockIds } from "@payproof/mocks";
import { server } from "@payproof/mocks/node";
import { screen, within } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { afterEach, beforeEach, expect, test } from "vitest";
import { setToken } from "@/lib/auth";
import { renderWithQuery } from "@/test/render";
import { ImportListScreen } from "./import-list-screen";

const ID = "00000000-0000-4000-8000-0000000000aa";
const summary: Schemas["ImportBatchSummary"] = {
  id: ID,
  source: "UPLOAD",
  customer_id: ID,
  owner_id: ID,
  created_by: ID,
  created_at: "2026-12-19T10:00:00Z",
  state: "PROCESSING",
  progress: {
    total: 4,
    queued: 1,
    processing: 0,
    ready: 1,
    duplicate: 1,
    needs_review: 0,
    failed: 1,
    cancelled: 0,
    done: 3,
  },
};

beforeEach(() => setToken(`mock.${mockIds.user("u1")}`));
afterEach(() => server.resetHandlers());

test("lists the batches with a link to each and a problem count", async () => {
  server.use(
    http.get("*/v1/import-batches", () =>
      HttpResponse.json({ items: [summary], next_cursor: null }),
    ),
  );
  renderWithQuery(<ImportListScreen />);
  const table = await screen.findByRole("table", { name: "İdxallar" });
  const row = within(table).getAllByRole("row")[1]!;
  expect(row).toHaveTextContent("3 / 4 işlənib · 2 problem");
  expect(within(row).getByRole("link", { name: /İdxala bax/ })).toHaveAttribute(
    "href",
    `/imports/${ID}`,
  );
});

test("no imports yet is an empty state", async () => {
  renderWithQuery(<ImportListScreen />);
  expect(await screen.findByText("Hələ idxal yoxdur")).toBeInTheDocument();
});
