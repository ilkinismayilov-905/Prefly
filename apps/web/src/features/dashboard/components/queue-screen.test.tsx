import { mockIds } from "@payproof/mocks";
import { server } from "@payproof/mocks/node";
import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { beforeEach, expect, test, vi } from "vitest";
import { setToken } from "@/lib/auth";
import { renderWithQuery } from "@/test/render";
import { OverviewScreen } from "./queue-screen";

const nav = vi.hoisted(() => ({ search: "", push: vi.fn() }));
vi.mock("next/navigation", () => ({
  useSearchParams: () => new URLSearchParams(nav.search),
  useRouter: () => ({ push: nav.push, replace: vi.fn() }),
}));
beforeEach(() => {
  setToken(`mock.${mockIds.user("u1")}`);
  nav.search = "";
  nav.push.mockClear();
});

// jsdom applies no container queries: the desktop table is the one checked here
const rows = async () =>
  within(await screen.findByRole("table", { name: /^Növbə: / }))
    .getAllByRole("row")
    .slice(1);

test("loading first, then the queue of open problems, longest waiting first", async () => {
  renderWithQuery(<OverviewScreen />);
  expect(screen.getAllByRole("status")[0]).toHaveTextContent("Yüklənir…");
  expect(await screen.findByText("A Distribusiya MMC · 8 noyabr 2026 vəziyyəti")).toBeVisible();
  expect(screen.getByRole("heading", { level: 1, name: "İcmal" })).toBeInTheDocument();
  const body = await rows();
  expect(body).toHaveLength(8);
  expect(within(body[0]!).getByRole("link", { name: "INV-1042" })).toHaveAttribute(
    "href",
    "/packages/0193a000-0000-7000-8002-000000001042",
  );
  // the discrepancy names the rule in words, not colour alone
  expect(body[0]).toHaveTextContent(/R-001\s*PO çatışmır\s*uyğunsuz · \+2 daha/);
  expect(body[0]).toHaveTextContent("5 gün");
});

test("status counters are the queue views and say how much waits", async () => {
  renderWithQuery(<OverviewScreen />);
  await screen.findByText("A Distribusiya MMC · 8 noyabr 2026 vəziyyəti"); // counts loaded
  const views = screen.getByRole("navigation", { name: "Növbə görünüşü" });
  const link = (name: RegExp) => within(views).getByRole("link", { name });
  expect(await within(views).findByRole("link", { name: /Açıq problemlər\s*8/ })).toHaveAttribute(
    "aria-current",
    "page",
  );
  expect(link(/Düzəliş tələb edir\s*4/)).toHaveAttribute("href", "/overview?view=fix");
  expect(link(/Təsdiq gözləyir\s*2/)).toHaveAttribute("href", "/overview?view=approval");
});

test("a view from the URL filters the queue; filters keep the view", async () => {
  nav.search = "view=approval";
  renderWithQuery(<OverviewScreen />);
  expect(await rows()).toHaveLength(2);
  // the rule filter only exists where packages have blockers
  expect(screen.queryByRole("combobox", { name: "Problem növü" })).toBeNull();
  await userEvent.selectOptions(
    screen.getByRole("combobox", { name: "Müştəri" }),
    "B Mağazalar Şəbəkəsi",
  );
  expect(nav.push).toHaveBeenCalledWith(
    `/overview?view=approval&customer_id=${mockIds.customer("c1")}`,
    { scroll: false },
  );
  expect(screen.getByRole("link", { name: "Bütün filtrlər" })).toHaveAttribute(
    "href",
    "/packages?status=READY_FOR_APPROVAL",
  );
});

test("period, owner and customer from the URL reach the counters, the queue links and the list", async () => {
  const owner = mockIds.user("u1");
  nav.search = `view=fix&owner_id=${owner}&from=2026-01-01&to=2026-12-31`;
  renderWithQuery(<OverviewScreen />);
  const views = screen.getByRole("navigation", { name: "Növbə görünüşü" });
  expect(await within(views).findByRole("link", { name: /Təsdiq gözləyir/ })).toHaveAttribute(
    "href",
    `/overview?view=approval&owner_id=${owner}&from=2026-01-01&to=2026-12-31`,
  );
  expect(screen.getByLabelText("Tarixdən")).toHaveValue("2026-01-01");
  expect(screen.getByRole("link", { name: "Bütün filtrlər" })).toHaveAttribute(
    "href",
    `/packages?status=NEEDS_FIX&owner_id=${owner}&from=2026-01-01&to=2026-12-31`,
  );
  await userEvent.click(screen.getByRole("button", { name: "Təmizlə" }));
  expect(nav.push).toHaveBeenCalledWith("/overview?view=fix", { scroll: false });
});

test("a period without packages is an empty state, not zero-filled panels", async () => {
  nav.search = "from=2020-01-01&to=2020-01-31";
  renderWithQuery(<OverviewScreen />);
  expect(await screen.findByText("Seçilmiş dövrdə paket yoxdur")).toBeVisible();
  expect(screen.queryByRole("region", { name: "Mənim işim" })).toBeNull();
});

test("the approver starts on what awaits their decision", async () => {
  setToken(`mock.${mockIds.user("u2")}`);
  renderWithQuery(<OverviewScreen />);
  await screen.findByText("A Distribusiya MMC · 8 noyabr 2026 vəziyyəti"); // counts loaded
  const views = screen.getByRole("navigation", { name: "Növbə görünüşü" });
  expect(await within(views).findByRole("link", { name: /Təsdiq gözləyir/ })).toHaveAttribute(
    "aria-current",
    "page",
  );
});

test("an empty view says so and offers to clear the filters", async () => {
  nav.search = `view=fix&issue=R-008`;
  renderWithQuery(<OverviewScreen />);
  expect(await screen.findByText("Bu növbədə paket yoxdur")).toBeVisible();
  await userEvent.click(screen.getAllByRole("button", { name: /Filtrləri təmizlə/ })[0]!);
  expect(nav.push).toHaveBeenCalledWith("/overview?view=fix", { scroll: false });
});

test("a failed load offers a retry", async () => {
  server.use(
    http.get(
      "*/v1/packages",
      () =>
        HttpResponse.json({ error: { code: "INTERNAL_ERROR", message: "Xəta" } }, { status: 500 }),
      { once: true },
    ),
  );
  renderWithQuery(<OverviewScreen />);
  expect(await screen.findByRole("alert")).toHaveTextContent("Məlumat yüklənmədi");
  await userEvent.click(screen.getByRole("button", { name: "Yenidən cəhd edin" }));
  expect(await rows()).toHaveLength(8);
});

test("all six queues are always listed, in order, each with its integer count", async () => {
  renderWithQuery(<OverviewScreen />);
  await screen.findByText("A Distribusiya MMC · 8 noyabr 2026 vəziyyəti"); // counts loaded
  const views = screen.getByRole("navigation", { name: "Növbə görünüşü" });
  const links = within(views).getAllByRole("link");
  expect(links.map((l) => l.textContent!.replace(/\d+$/, ""))).toEqual([
    "Açıq problemlər",
    "Düzəliş tələb edir",
    "Yoxlama tələb edir",
    "Təsdiq gözləyir",
    "Göndərilməyə hazır",
    "Emal olunur",
  ]);
  links.forEach((l) => expect(l.textContent).toMatch(/\d+$/));
});
