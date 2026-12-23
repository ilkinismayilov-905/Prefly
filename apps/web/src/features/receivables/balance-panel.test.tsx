import type { Schemas } from "@payproof/api-client";
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { BalancePanel } from "./balance-panel";

function makeReceivable(
  overrides: Partial<Schemas["Receivable"]> = {},
): Schemas["Receivable"] {
  return {
    amount: { amount: "1250.50", currency: "AZN" },
    balance: { amount: "450.25", currency: "AZN" },
    paid_state: "UNPAID",
    due_date: "2026-12-31",
    overdue_days: 0,
    ...overrides,
  } as Schemas["Receivable"];
}

describe("BalancePanel", () => {
  afterEach(() => {
    cleanup();
  });

  it("shows the current label when overdue_days is 0", () => {
    render(<BalancePanel receivable={makeReceivable({ overdue_days: 0 })} />);

    expect(screen.getByText("Gecikmə yoxdur (Cari)")).toBeTruthy();
  });

  it("shows 12 days when overdue_days is 12", () => {
    render(<BalancePanel receivable={makeReceivable({ overdue_days: 12 })} />);

    expect(screen.getByText("12 gün")).toBeTruthy();
  });

  it("renders exact amount and balance strings with currency", () => {
    render(
      <BalancePanel
        receivable={makeReceivable({
          amount: { amount: "1250.50", currency: "AZN" },
          balance: { amount: "450.25", currency: "AZN" },
        })}
      />,
    );

    expect(screen.getByText("1250.50 AZN")).toBeTruthy();
    expect(screen.getByText("450.25 AZN")).toBeTruthy();
  });

  it("shows the partial label when paid_state is PARTIAL", () => {
    render(<BalancePanel receivable={makeReceivable({ paid_state: "PARTIAL" })} />);

    expect(screen.getByText("Qismən ödənilib")).toBeTruthy();
  });
});
