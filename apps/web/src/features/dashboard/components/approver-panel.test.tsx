import { render, screen, within } from "@testing-library/react";
import { expect, test } from "vitest";
import { ApproverPanel } from "./approver-panel";

const total = (amount: string, currency: "AZN" | "USD", n: number) => ({
  total: { amount, currency },
  package_count: n,
});

test("the queue shows AZN and USD on separate rows and links to the registry", () => {
  render(
    <ApproverPanel
      readyCount={3}
      readyAmounts={[total("9000.00", "AZN", 2), total("100.00", "USD", 1)]}
    />,
  );
  const table = screen.getByRole("table", { name: /Təsdiq növbəsi/ });
  const rows = within(table).getAllByRole("row").slice(1);
  expect(rows).toHaveLength(2);
  expect(rows[0]).toHaveTextContent("AZN");
  expect(rows[0]).toHaveTextContent("9.000,00 AZN");
  expect(rows[1]).toHaveTextContent("100,00 USD");
  expect(screen.getByRole("link", { name: "Təsdiq gözləyən paketlərə bax (3)" })).toHaveAttribute(
    "href",
    "/packages?status=READY_FOR_APPROVAL",
  );
  // no metrics yet: the time is not made up
  expect(screen.getByText("Göstəricilər hələ yüklənməyib.")).toBeVisible();
});

test("an empty queue says so instead of showing a zero total", () => {
  render(<ApproverPanel readyCount={0} readyAmounts={[]} processing={null} />);
  expect(screen.getByText("Təsdiq gözləyən paket yoxdur.")).toBeVisible();
  expect(screen.queryByRole("table")).toBeNull();
});

test("average processing time is shown as the server's decimal, or as not measured", () => {
  const { rerender } = render(
    <ApproverPanel
      readyCount={0}
      readyAmounts={[]}
      processing={{ average_hours: "26.5", sample_count: 4 }}
    />,
  );
  expect(screen.getByText("26,5 saat")).toBeVisible();
  expect(screen.getByText(/4 paket üzrə/)).toBeVisible();
  rerender(<ApproverPanel readyCount={0} readyAmounts={[]} processing={null} />);
  expect(screen.getByText(/ölçülməyib/)).toBeVisible();
  expect(screen.queryByText(/saat$/)).toBeNull();
});
