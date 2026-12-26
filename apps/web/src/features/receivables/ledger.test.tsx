import type { Schemas } from "@payproof/api-client";
import { cleanup, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { Ledger } from "./ledger";

const mutate = vi.fn();
let permissions: string[] = ["MANAGE_RECEIVABLES"];
let pending = false;

vi.mock("@/features/auth", () => ({ useMe: () => ({ data: { permissions } }) }));
vi.mock("./queries", () => ({
  useReverseEntry: () => ({ mutate, isPending: pending, isError: false, error: null }),
}));

const entry = (over: Partial<Schemas["ReceivableEntry"]>): Schemas["ReceivableEntry"] => ({
  id: "e1",
  kind: "PAYMENT",
  amount: "2000.00",
  currency: "AZN",
  entry_date: "2026-07-01",
  reference: "BANK-1",
  created_at: "2026-07-01T08:00:00Z",
  ...over,
});

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
  permissions = ["MANAGE_RECEIVABLES"];
  pending = false;
});

describe("Ledger", () => {
  it("says so when nothing was paid yet", () => {
    render(<Ledger packageId="p1" entries={[]} />);
    expect(screen.getByText("Hələ ödəniş qeydə alınmayıb.")).toBeInTheDocument();
  });

  it("lists payments and reversals, and marks a reversed payment", () => {
    render(
      <Ledger
        packageId="p1"
        entries={[
          entry({}),
          entry({ id: "e2", kind: "REVERSAL", reference: "REV-1", reverses_entry_id: "e1" }),
        ]}
      />,
    );
    expect(screen.getByText("BANK-1")).toBeInTheDocument();
    expect(screen.getByText("REV-1")).toBeInTheDocument();
    expect(screen.getByText("Geri qaytarılıb")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Geri qaytar$/ })).toBeNull();
  });

  it("without MANAGE_RECEIVABLES there is no reverse button", () => {
    permissions = ["VIEW"];
    render(<Ledger packageId="p1" entries={[entry({})]} />);
    expect(screen.queryByRole("button", { name: "Geri qaytar" })).toBeNull();
  });

  it("a manager reverses a payment with a required reference", async () => {
    const user = userEvent.setup();
    render(<Ledger packageId="p1" entries={[entry({})]} />);
    await user.click(screen.getByRole("button", { name: "Geri qaytar" }));
    const form = screen.getByRole("form", { name: "Ödənişi geri qaytar" });
    await user.click(within(form).getByRole("button", { name: "Geri qaytarmanı təsdiqlə" }));
    expect(mutate).not.toHaveBeenCalled();
    expect(within(form).getByRole("alert")).toHaveTextContent("İstinad nömrəsi daxil edin");

    await user.type(within(form).getByLabelText("İstinad nömrəsi"), " REV-9 ");
    await user.type(within(form).getByLabelText("Səbəb"), "Səhv hesab");
    await user.click(within(form).getByRole("button", { name: "Geri qaytarmanı təsdiqlə" }));
    expect(mutate).toHaveBeenCalledWith(
      { entryId: "e1", body: { reference: "REV-9", note: "Səhv hesab" } },
      expect.anything(),
    );
  });
});
