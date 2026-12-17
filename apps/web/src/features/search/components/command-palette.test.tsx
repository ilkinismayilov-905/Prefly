import { mockIds } from "@payproof/mocks";
import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, test, vi } from "vitest";
import { setToken } from "@/lib/auth";
import { renderWithQuery } from "@/test/render";
import { CommandPalette } from "./command-palette";

const push = vi.hoisted(() => vi.fn());
vi.mock("next/navigation", () => ({ useRouter: () => ({ push }) }));
beforeEach(() => {
  setToken(`mock.${mockIds.user("u1")}`);
  push.mockClear();
});

test("finds an invoice, tells it apart by customer, version and ID, and opens it with Enter", async () => {
  const onOpenChange = vi.fn();
  renderWithQuery(<CommandPalette open onOpenChange={onOpenChange} />);
  const box = screen.getByRole("combobox", { name: "Sürətli axtarış" });
  expect(screen.getByRole("status")).toHaveTextContent("Ən azı 2 simvol");

  await userEvent.type(box, "INV-1042");
  const option = await screen.findByRole("option", { name: /INV-1042/ });
  expect(option).toHaveTextContent(/versiya \d+/);
  expect(option).toHaveTextContent(/ID …\w{6}/);
  expect(option).toHaveAttribute("aria-selected", "true");

  await userEvent.keyboard("{Enter}");
  expect(push).toHaveBeenCalledWith("/packages/0193a000-0000-7000-8002-000000001042");
  expect(onOpenChange).toHaveBeenCalledWith(false);
});

test("a query with no match says so", async () => {
  renderWithQuery(<CommandPalette open onOpenChange={vi.fn()} />);
  await userEvent.type(screen.getByRole("combobox"), "zzzzzz");
  expect(await screen.findByText("Heç nə tapılmadı")).toBeInTheDocument();
});
