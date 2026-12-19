import type { Schemas } from "@payproof/api-client";
import { mockIds } from "@payproof/mocks";
import { server } from "@payproof/mocks/node";
import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { beforeEach, expect, test } from "vitest";
import { setToken } from "@/lib/auth";
import { renderWithQuery } from "@/test/render";
import { Editor, HideForm } from "./comment-forms";

const u1 = mockIds.user("u1");
const pkg = mockIds.pkg("pkg_1042");
beforeEach(() => setToken(`mock.${u1}`));

const comment = {
  id: "0193a000-0000-7000-8011-000000000001",
  body: "PO nömrəsi çatışmır",
  mentions: [],
} as unknown as Schemas["Comment"];

test("hiding needs a reason of 5+ characters", async () => {
  renderWithQuery(<HideForm id={comment.id} packageId={pkg} onDone={() => {}} />);
  const send = screen.getByRole("button", { name: "Gizlət" });
  expect(send).toBeDisabled();
  await userEvent.type(screen.getByRole("textbox", { name: "Gizlətmə səbəbi" }), "Səhv paket");
  expect(send).toBeEnabled();
});

test("MENTION_NOT_ALLOWED is explained in Azerbaijani next to the editor", async () => {
  const details = { reason: "MENTION_NOT_ALLOWED" };
  server.use(
    http.patch("*/v1/comments/:id", () =>
      HttpResponse.json(
        { error: { code: "VALIDATION_ERROR", message: "x", details } },
        { status: 422 },
      ),
    ),
  );
  renderWithQuery(<Editor comment={comment} packageId={pkg} onDone={() => {}} />);
  await userEvent.type(screen.getByRole("combobox"), "!");
  await userEvent.click(screen.getByRole("button", { name: "Yadda saxla" }));
  expect(await screen.findByRole("alert")).toHaveTextContent(/baxa bilmir/);
});
