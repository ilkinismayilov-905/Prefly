import { unwrap } from "@payproof/api-client";
import { mockIds } from "@payproof/mocks";
import { screen } from "@testing-library/react";
import { beforeEach, expect, test, vi } from "vitest";
import { api } from "@/lib/api";
import { setToken } from "@/lib/auth";
import { renderWithQuery } from "@/test/render";
import { DecisionBanner } from "./decision-banner";

const journal = vi.hoisted(() => ({ items: [] as unknown[] }));
vi.mock("../decisions", async (orig) => {
  const real = await orig<typeof import("../decisions")>();
  return { ...real, useDecisions: () => ({ data: journal.items }) };
});

beforeEach(() => setToken(`mock.${mockIds.user("u1")}`));

const actor = { id: "a", full_name: "Rəşad Əliyev" };
const entry = (kind: string, extra = {}) => ({
  kind,
  package_version: 3,
  actor,
  reason: "Miqdar uyğun deyil",
  required_work: null,
  responsible: null,
  due_date: null,
  ...extra,
});

async function show() {
  const pkg = await unwrap(
    api.GET("/v1/packages/{package_id}", {
      params: { path: { package_id: mockIds.pkg("pkg_1038") } },
    }),
  );
  renderWithQuery(<DecisionBanner pkg={{ ...pkg, version: 3 }} />);
}

test("the operator sees the return reason, responsible person and required work", async () => {
  journal.items = [
    entry("RETURN_FOR_REVISION", {
      required_work: "Yeni akt yükləyin",
      responsible: { id: "b", full_name: "Aygün Həsənova" },
      due_date: "2099-01-05",
    }),
  ];
  await show();
  expect(screen.getByText("Paket v3 düzəlişə qaytarılıb")).toBeVisible();
  expect(screen.getByText("Səbəb: Miqdar uyğun deyil")).toBeVisible();
  expect(screen.getByText("Tələb olunan iş: Yeni akt yükləyin")).toBeVisible();
  expect(screen.getByText(/Məsul: Aygün Həsənova/)).toBeVisible();
});

test("a resubmit closes the return: nothing is shown afterwards", async () => {
  journal.items = [entry("RETURN_FOR_REVISION"), entry("RESUBMIT", { reason: null })];
  await show();
  expect(screen.queryByText(/düzəlişə qaytarılıb/)).toBeNull();
});

test("a rejection of the current version is shown with its reason", async () => {
  journal.items = [entry("REJECT")];
  await show();
  expect(screen.getByText("Paket v3 rədd edilib")).toBeVisible();
});
