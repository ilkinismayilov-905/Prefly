import { mockIds } from "@payproof/mocks";
import { server } from "@payproof/mocks/node";
import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { beforeEach, expect, test, vi } from "vitest";
import { setToken } from "@/lib/auth";
import { renderWithQuery } from "@/test/render";
import { ReceivableReportScreen } from "./report-screen";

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

const money = (amount: string, currency: "AZN" | "USD") => ({ amount, currency });
const report = {
  items: [
    {
      id: "r1",
      package: { id: "p1", invoice_number: "INV-1" },
      customer: { id: "c1", name: "Alfa MMC" },
      amount: money("6000.00", "AZN"),
      balance: money("2500.00", "AZN"),
      paid_state: "PARTIAL",
      due_date: "2026-07-01",
      overdue_days: 14,
      aging_bucket: "1-30",
    },
    {
      id: "r2",
      package: { id: "p2", invoice_number: "INV-3" },
      customer: { id: "c1", name: "Alfa MMC" },
      amount: money("500.00", "USD"),
      balance: money("500.00", "USD"),
      paid_state: "UNPAID",
      aging_bucket: "UNKNOWN",
    },
  ],
  totals: [
    {
      currency: "AZN",
      count: 1,
      amount: money("6000.00", "AZN"),
      balance: money("2500.00", "AZN"),
      overdue_balance: money("2500.00", "AZN"),
    },
    {
      currency: "USD",
      count: 1,
      amount: money("500.00", "USD"),
      balance: money("500.00", "USD"),
      overdue_balance: money("0.00", "USD"),
    },
  ],
  total_count: 2,
  excluded_unknown_due: 3,
};

test("rows, totals per currency and an unknown due date that is said, not hidden", async () => {
  server.use(http.get("*/v1/receivables", () => HttpResponse.json(report)));
  renderWithQuery(<ReceivableReportScreen />);
  const totals = await screen.findByRole("region", { name: "Valyuta üzrə cəmlər" });
  expect(
    within(totals)
      .getAllByRole("term")
      .map((t) => t.textContent),
  ).toEqual([expect.stringMatching(/^AZN/), expect.stringMatching(/^USD/)]);
  expect(within(totals).getAllByText(/2\.500,00 AZN/)).not.toHaveLength(0);
  const table = screen.getByRole("table", { name: "Debitor borcu" });
  const [first, second] = within(table).getAllByRole("row").slice(1);
  expect(first).toHaveTextContent("Qismən ödənilib");
  expect(first).toHaveTextContent("14 gün");
  expect(second).toHaveTextContent("Naməlum");
  expect(second).toHaveTextContent("Son tarix naməlum");
  expect(within(first!).getByRole("link", { name: "INV-1" })).toHaveAttribute(
    "href",
    "/packages/p1",
  );
  expect(screen.getByText(/3 borcun son ödəmə tarixi naməlumdur/)).toBeInTheDocument();
});

test("the filters in the URL are sent to the server and a changed filter goes back to the URL", async () => {
  let seen = "";
  server.use(
    http.get("*/v1/receivables", ({ request }) => {
      seen = new URL(request.url).search;
      return HttpResponse.json({ ...report, excluded_unknown_due: 0 });
    }),
  );
  nav.search = "currency=USD&from=2026-07-01&cursor=abc&junk=1";
  renderWithQuery(<ReceivableReportScreen />);
  await screen.findByRole("table", { name: "Debitor borcu" });
  expect(seen).toContain("currency=USD");
  expect(seen).toContain("from=2026-07-01");
  expect(seen).toContain("cursor=abc");
  expect(seen).not.toContain("junk");
  await userEvent.selectOptions(screen.getByLabelText("Valyuta"), "AZN");
  expect(nav.push).toHaveBeenCalledWith("/receivables?currency=AZN&from=2026-07-01", {
    scroll: false,
  });
});

test("an empty report says so", async () => {
  server.use(
    http.get("*/v1/receivables", () =>
      HttpResponse.json({ items: [], totals: [], total_count: 0, excluded_unknown_due: 0 }),
    ),
  );
  renderWithQuery(<ReceivableReportScreen />);
  expect(await screen.findByText("Debitor borcu tapılmadı")).toBeInTheDocument();
});
