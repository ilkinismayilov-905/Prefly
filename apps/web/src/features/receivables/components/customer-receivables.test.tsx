import { mockIds } from "@payproof/mocks";
import { server } from "@payproof/mocks/node";
import { screen } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { beforeEach, expect, test } from "vitest";
import { setToken } from "@/lib/auth";
import { renderWithQuery } from "@/test/render";
import { CustomerReceivables } from "./customer-receivables";

beforeEach(() => setToken(`mock.${mockIds.user("u1")}`));

const money = (amount: string) => ({ amount, currency: "AZN" });

test("asks only for this customer and links to the filtered report", async () => {
  let seen = "";
  server.use(
    http.get("*/v1/receivables", ({ request }) => {
      seen = new URL(request.url).search;
      return HttpResponse.json({
        items: [],
        totals: [
          {
            currency: "AZN",
            count: 2,
            amount: money("100.00"),
            balance: money("40.00"),
            overdue_balance: money("0.00"),
          },
        ],
        total_count: 2,
        excluded_unknown_due: 0,
      });
    }),
  );
  renderWithQuery(<CustomerReceivables customerId="c-1" />);
  expect(await screen.findByRole("link", { name: "Hesabata keç" })).toHaveAttribute(
    "href",
    "/receivables?customer_id=c-1",
  );
  expect(seen).toContain("customer_id=c-1");
});

test("a customer without exported invoices says so", async () => {
  server.use(
    http.get("*/v1/receivables", () =>
      HttpResponse.json({ items: [], totals: [], total_count: 0, excluded_unknown_due: 0 }),
    ),
  );
  renderWithQuery(<CustomerReceivables customerId="c-1" />);
  expect(
    await screen.findByText("Bu müştəri üçün ixrac edilmiş faktura yoxdur."),
  ).toBeInTheDocument();
});
