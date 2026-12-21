import { profileText as t } from "@payproof/api-client/i18n";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ContractReviewItems } from "./contract-review-items";

const mutate = vi.fn();
const useContractReviews = vi.fn();
const useRequirementHistory = vi.fn();
const useCan = vi.fn();

vi.mock("../queries", () => ({
  useContractReviews: (...args: unknown[]) => useContractReviews(...args),
  useRequirementHistory: (...args: unknown[]) => useRequirementHistory(...args),
  useDecideContractReview: () => ({ mutate, isPending: false, isError: false }),
}));
vi.mock("@/features/auth", () => ({ useCan: (...args: unknown[]) => useCan(...args) }));

afterEach(cleanup);
beforeEach(() => {
  vi.clearAllMocks();
  useCan.mockReturnValue(true);
  useRequirementHistory.mockReturnValue({ data: [{ version: 3 }] });
});

describe("ContractReviewItems", () => {
  it("renders empty state when no open items exist", () => {
    useContractReviews.mockReturnValue({ data: [], isPending: false, isError: false });
    render(<ContractReviewItems customerId="c1" />);
    expect(screen.getByText(t.reviews.empty)).toBeTruthy();
  });

  it("renders open item and refuses dismiss note under 10 chars", () => {
    useContractReviews.mockReturnValue({
      data: [
        {
          id: "r1",
          contract_id: "k1",
          status: "OPEN",
          reason: "CONFLICT",
          kind: "PRICE",
          page: 2,
          quote: "±0.05",
          value: "0.02",
          proposed_value: "0.05",
          impact_packages: 4,
          created_at: "2026-01-01T00:00:00Z",
        },
      ],
      isPending: false,
      isError: false,
    });
    render(<ContractReviewItems customerId="c1" />);
    expect(screen.getByText("CONFLICT")).toBeTruthy();
    expect(screen.getByText(/±0\.05/)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: t.reviews.dismiss }));
    fireEvent.change(screen.getByLabelText(t.reviews.noteLabel), { target: { value: "short" } });
    fireEvent.click(screen.getByRole("button", { name: t.reviews.confirmDismiss }));
    expect(mutate).not.toHaveBeenCalled();
    expect(screen.getByText(t.reviews.noteError)).toBeTruthy();
  });
});
