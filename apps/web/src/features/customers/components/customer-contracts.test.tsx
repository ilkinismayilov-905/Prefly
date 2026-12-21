import { profileText as t } from "@payproof/api-client/i18n";
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { useCustomerContracts } from "../queries";
import { ContractsSection } from "./customer-contracts";

vi.mock("../queries", () => ({
  useCustomerContracts: vi.fn(),
}));
// review items have their own test; this one covers the contract list only
vi.mock("./contract-review-items", () => ({ ContractReviewItems: () => null }));

describe("ContractsSection", () => {
  afterEach(() => {
    cleanup();
    vi.clearAllMocks();
  });

  it("renders the empty state when there are no contracts", () => {
    vi.mocked(useCustomerContracts).mockReturnValue({
      isPending: false,
      isError: false,
      data: [],
    } as unknown as ReturnType<typeof useCustomerContracts>);

    render(<ContractsSection customerId="cust-1" />);

    expect(useCustomerContracts).toHaveBeenCalledWith("cust-1");
    expect(screen.getByText(t.sections.contract)).toBeTruthy();
    expect(screen.getByText(t.contractsEmpty)).toBeTruthy();
  });

  it("renders contract versions with status, effective dates, and filename", () => {
    vi.mocked(useCustomerContracts).mockReturnValue({
      isPending: false,
      isError: false,
      data: [
        {
          version: 2,
          status: "active",
          effective_from: "2026-01-01",
          effective_to: "2026-12-31",
          filename: "contract-v2.pdf",
        },
        {
          version: 1,
          status: "superseded",
          effective_from: "2025-01-01",
          effective_to: null,
          filename: "contract-v1.pdf",
        },
      ],
    } as unknown as ReturnType<typeof useCustomerContracts>);

    render(<ContractsSection customerId="cust-2" />);

    expect(screen.getByText(/contract-v2\.pdf/)).toBeTruthy();
    expect(screen.getByText(/contract-v1\.pdf/)).toBeTruthy();
    expect(screen.getByText(/2026-01-01 – 2026-12-31/)).toBeTruthy();
    expect(screen.getByText(/2025-01-01/)).toBeTruthy();
    expect(screen.getByText(/active/)).toBeTruthy();
    expect(screen.getByText(/superseded/)).toBeTruthy();
  });
});
