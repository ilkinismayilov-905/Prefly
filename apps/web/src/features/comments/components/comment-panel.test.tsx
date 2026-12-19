import { unwrap } from "@payproof/api-client";
import { mockIds } from "@payproof/mocks";
import { server } from "@payproof/mocks/node";
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { beforeEach, expect, test, vi } from "vitest";
import { api } from "@/lib/api";
import { setToken } from "@/lib/auth";
import { renderWithQuery } from "@/test/render";
import { CommentPanel } from "./comment-panel";

const pkg = mockIds.pkg("pkg_1042");
const as = (u: string) => setToken(`mock.${mockIds.user(u)}`);
beforeEach(() => {
  as("u1");
  window.location.hash = "";
  Element.prototype.scrollIntoView = vi.fn();
});
const seed = (body: string, parent_id?: string) =>
  unwrap(
    api.POST("/v1/packages/{package_id}/comments", {
      params: { path: { package_id: pkg } },
      body: { body, target: { type: "PACKAGE" }, parent_id },
    }),
  );

test("an empty thread says so; a comment is posted and then listed with its version badge", async () => {
  renderWithQuery(<CommentPanel packageId={pkg} />);
  expect(await screen.findByText("Hələ şərh yoxdur.")).toBeInTheDocument();
  await userEvent.type(screen.getByRole("combobox", { name: "Yeni şərh" }), "Sənəd çatışmır");
  await userEvent.click(screen.getByRole("button", { name: "Göndər" }));
  const item = await screen.findByRole("listitem");
  expect(item).toHaveTextContent("Sənəd çatışmır");
  expect(item).toHaveTextContent("Aygün Məmmədova");
  expect(item).toHaveTextContent(/v\d+/);
  expect(screen.getByRole("combobox")).toHaveValue("");
});

test("a reply is nested under its thread", async () => {
  const root = await seed("Kök şərh");
  await seed("Cavab şərhi", root.id);
  renderWithQuery(<CommentPanel packageId={pkg} />);
  const top = (await screen.findByText("Kök şərh")).closest("li")!;
  expect(within(top).getByText("Cavab şərhi")).toBeInTheDocument();
  await userEvent.click(within(top).getAllByRole("button", { name: "Cavab ver" })[0]!);
  expect(screen.getByRole("combobox", { name: "Aygün Məmmədova adlı şəxsə cavab" })).toBeVisible();
});

test("the auditor reads the thread without a composer or any control", async () => {
  await seed("Daxili qeyd");
  as("u5");
  renderWithQuery(<CommentPanel packageId={pkg} />);
  expect(await screen.findByText("Daxili qeyd")).toBeInTheDocument();
  expect(screen.getByText("Şərhləri yalnız oxuya bilərsiniz.")).toBeInTheDocument();
  expect(screen.queryByRole("combobox")).toBeNull();
  expect(screen.queryAllByRole("button")).toEqual([]);
});

test("a #comment-<id> in the URL focuses that comment", async () => {
  const c = await seed("Hədəf şərh");
  window.location.hash = `#comment-${c.id}`;
  renderWithQuery(<CommentPanel packageId={pkg} />);
  await waitFor(() => expect(document.activeElement).toHaveAttribute("id", `comment-${c.id}`));
});

test("a failed load shows an error with retry", async () => {
  server.use(http.get("*/v1/packages/:id/comments", () => HttpResponse.json({}, { status: 500 })));
  renderWithQuery(<CommentPanel packageId={pkg} />);
  expect(await screen.findByRole("alert")).toHaveTextContent("Şərhlər yüklənmədi.");
  expect(screen.getByRole("button", { name: "Yenidən cəhd edin" })).toBeInTheDocument();
});
