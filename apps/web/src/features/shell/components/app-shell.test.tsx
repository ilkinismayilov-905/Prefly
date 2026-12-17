import { mockIds } from "@payproof/mocks";
import { act, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, test, vi } from "vitest";
import { authKeys } from "@/features/auth";
import { setToken } from "@/lib/auth";
import { renderWithQuery, testQueryClient } from "@/test/render";
import { AppShell } from "./app-shell";

vi.mock("next/navigation", () => ({
  usePathname: () => "/overview",
  useSearchParams: () => new URLSearchParams(),
  useRouter: () => ({ push: vi.fn(), replace: vi.fn() }),
}));
beforeEach(() => {
  setToken(`mock.${mockIds.user("u1")}`);
  localStorage.clear();
});

const shell = () => renderWithQuery(<AppShell>məzmun</AppShell>);

test("skip link jumps to the main content", () => {
  shell();
  expect(screen.getByRole("link", { name: "Məzmuna keç" })).toHaveAttribute("href", "#content");
  expect(screen.getByRole("main")).toHaveAttribute("id", "content");
});

test("the collapsed sidebar is remembered", async () => {
  const first = shell();
  const toggle = screen.getByRole("button", { name: "Menyunu yığ" });
  expect(toggle).toHaveAttribute("aria-expanded", "true");
  await userEvent.click(toggle);
  expect(screen.getByRole("button", { name: "Menyunu genişləndir" })).toHaveAttribute(
    "aria-expanded",
    "false",
  );
  first.unmount();
  shell();
  expect(screen.getByRole("button", { name: "Menyunu genişləndir" })).toBeInTheDocument();
});

test("mobile drawer: opens from the menu button, closes on Esc and after navigating", async () => {
  shell();
  const menuButton = screen.getByRole("button", { name: "Menyunu aç" });
  expect(menuButton).toHaveAttribute("aria-expanded", "false");
  expect(menuButton).toHaveAttribute("aria-haspopup", "dialog");
  await userEvent.click(menuButton);
  const drawer = await screen.findByRole("dialog", { name: "Menyu" });
  expect(menuButton).toHaveAttribute("aria-expanded", "true");
  expect(drawer).toContainElement(screen.getAllByRole("link", { name: "İcmal" }).at(-1)!);
  await userEvent.keyboard("{Escape}");
  await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
  expect(screen.getByRole("button", { name: "Menyunu aç" })).toHaveFocus();

  await userEvent.click(screen.getByRole("button", { name: "Menyunu aç" }));
  const links = await screen.findAllByRole("link", { name: /^Tapşırıqlar/ });
  await userEvent.click(links.at(-1)!);
  await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
});

test("switching accounts remounts the page, so a dialog or form of the previous user is gone", async () => {
  const client = testQueryClient();
  renderWithQuery(
    <AppShell>
      <input aria-label="qeyd" />
    </AppShell>,
    client,
  );
  const note = await screen.findByLabelText("qeyd");
  await userEvent.type(note, "yarımçıq");
  setToken(`mock.${mockIds.user("u2")}`);
  await act(() => client.resetQueries({ queryKey: authKeys.me() }));
  await waitFor(() => expect(screen.getByLabelText("qeyd")).toHaveValue(""));
});
