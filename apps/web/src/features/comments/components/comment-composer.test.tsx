import { unwrap } from "@payproof/api-client";
import { mockIds } from "@payproof/mocks";
import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, test, vi } from "vitest";
import { api } from "@/lib/api";
import { setToken } from "@/lib/auth";
import { renderWithQuery } from "@/test/render";
import { Composer } from "./comment-composer";

const pkg = mockIds.pkg("pkg_1042");
beforeEach(() => setToken(`mock.${mockIds.user("u1")}`));
const stored = () =>
  unwrap(
    api.GET("/v1/packages/{package_id}/comments", { params: { path: { package_id: pkg } } }),
  ).then((list) => list.items);

test("sending creates a package comment and clears the box", async () => {
  const onClear = vi.fn();
  renderWithQuery(<Composer packageId={pkg} reply={null} onClear={onClear} />);
  const send = screen.getByRole("button", { name: "Göndər" });
  expect(send).toBeDisabled();
  await userEvent.type(screen.getByRole("combobox", { name: "Yeni şərh" }), "Sənəd çatışmır");
  await userEvent.click(send);
  await vi.waitFor(() => expect(onClear).toHaveBeenCalled());
  expect(screen.getByRole("combobox")).toHaveValue("");
  const [created] = await stored();
  expect(created).toMatchObject({ body: "Sənəd çatışmır", target: { type: "PACKAGE" } });
});

test("a reply is labelled with its parent's author and keeps its id", async () => {
  const root = await unwrap(
    api.POST("/v1/packages/{package_id}/comments", {
      params: { path: { package_id: pkg } },
      body: { body: "Kök", target: { type: "PACKAGE" } },
    }),
  );
  const onClear = vi.fn();
  renderWithQuery(<Composer packageId={pkg} reply={root} onClear={onClear} />);
  await userEvent.type(
    screen.getByRole("combobox", { name: "Aygün Məmmədova adlı şəxsə cavab" }),
    "Cavab",
  );
  await userEvent.click(screen.getByRole("button", { name: "Göndər" }));
  await vi.waitFor(() => expect(onClear).toHaveBeenCalled());
  expect((await stored()).at(-1)).toMatchObject({ body: "Cavab", parent_id: root.id });
});
