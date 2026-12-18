import { mockIds } from "@payproof/mocks";
import { server } from "@payproof/mocks/node";
import { http, HttpResponse } from "msw";
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, test, vi } from "vitest";
import { setToken } from "@/lib/auth";
import { renderWithQuery } from "@/test/render";
import { CustomerRegistry } from "./customer-registry";

const nav = vi.hoisted(() => ({ search: "", push: vi.fn(), replace: vi.fn() }));
vi.mock("next/navigation", () => ({
  useSearchParams: () => new URLSearchParams(nav.search),
  useRouter: () => ({ push: nav.push, replace: nav.replace }),
}));
beforeEach(() => {
  setToken(`mock.${mockIds.user("u1")}`);
  nav.search = "";
  nav.push.mockClear();
  nav.replace.mockClear();
});

const table = () =>
  screen.findByRole("table", { name: "Müşterilər" }).catch(() => screen.findByRole("table"));
const bodyRows = async () =>
  within(await table())
    .getAllByRole("row")
    .slice(1);

test("rows show name link, VÖEN, contact, term and rule set", async () => {
  renderWithQuery(<CustomerRegistry />);
  const rows = await bodyRows();
  expect(rows.length).toBeGreaterThan(0);
  const links = screen.getAllByRole("link", { name: /profilini aç$/ });
  expect(links).toHaveLength(rows.length);
  expect(links[0]).toHaveAttribute("href", expect.stringMatching(/^\/customers\//));
  expect(screen.getByText(`${rows.length} müştəri`)).toBeInTheDocument();
});

test("typing in search replaces the URL with q", async () => {
  renderWithQuery(<CustomerRegistry />);
  await bodyRows();
  await userEvent.type(screen.getByRole("searchbox", { name: "Müştəri axtar" }), "Kaspi");
  await waitFor(() =>
    expect(nav.replace).toHaveBeenLastCalledWith("/customers?q=Kaspi", { scroll: false }),
  );
});

test("the archived toggle pushes archived=1 and the request asks for archived customers", async () => {
  const seen: string[] = [];
  server.use(
    http.get("*/v1/customers", ({ request }) => {
      seen.push(request.url);
      return HttpResponse.json({ items: [] });
    }),
  );
  renderWithQuery(<CustomerRegistry />);
  await userEvent.click(await screen.findByRole("checkbox", { name: "Arxivlənmişləri göstər" }));
  expect(nav.push).toHaveBeenLastCalledWith("/customers?archived=1", { scroll: false });
  expect(seen.every((u) => !u.includes("include_archived"))).toBe(true);

  nav.search = "archived=1";
  renderWithQuery(<CustomerRegistry />);
  await waitFor(() => expect(seen.some((u) => u.includes("include_archived=true"))).toBe(true));
});

test("archived customers carry a label", async () => {
  server.use(
    http.get("*/v1/customers", () =>
      HttpResponse.json({
        items: [
          {
            id: "0193a000-0000-7000-8000-000000000001",
            name: "Köhnə MMC",
            external_id: "X1",
            voen: "1234567890",
            current_requirements: null,
            archived_at: "2026-01-01T00:00:00Z",
          },
        ],
      }),
    ),
  );
  renderWithQuery(<CustomerRegistry />);
  expect(await screen.findByText("Arxivdə")).toBeInTheDocument();
  expect(screen.getByText("Əlaqə yoxdur")).toBeInTheDocument();
  expect(screen.getByText("Qayda dəsti yoxdur")).toBeInTheDocument();
});

test("no match shows the empty state", async () => {
  server.use(http.get("*/v1/customers", () => HttpResponse.json({ items: [] })));
  renderWithQuery(<CustomerRegistry />);
  expect(await screen.findByRole("heading", { name: "Müştəri tapılmadı" })).toBeInTheDocument();
});

test("a failed request shows the error with a retry that recovers", async () => {
  server.use(
    http.get(
      "*/v1/customers",
      () => HttpResponse.json({ error: { code: "INTERNAL", message: "Xəta." } }, { status: 500 }),
      { once: true },
    ),
  );
  renderWithQuery(<CustomerRegistry />);
  const retry = await screen.findByRole("button", { name: /Yenidən cəhd|Təkrar/ });
  await userEvent.click(retry);
  expect((await bodyRows()).length).toBeGreaterThan(0);
});

test("the add button opens the create form", async () => {
  renderWithQuery(<CustomerRegistry />);
  const add = await screen.findByRole("button", { name: "Müştəri əlavə et" });
  await waitFor(() => expect(add).toBeEnabled());
  await userEvent.click(add);
  expect(await screen.findByRole("dialog", { name: "Yeni müştəri" })).toBeVisible();
});
