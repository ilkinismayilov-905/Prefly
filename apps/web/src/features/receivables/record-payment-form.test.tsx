import { fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { RecordPaymentForm } from "./record-payment-form";

const mockUseMe = vi.fn();
const mockMutate = vi.fn();

vi.mock("@/features/auth", () => ({
  useMe: () => mockUseMe(),
}));

vi.mock("./queries", () => ({
  useRecordPayment: () => ({
    mutate: mockMutate,
    isPending: false,
    isError: false,
    error: null,
  }),
}));

describe("RecordPaymentForm", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockUseMe.mockReturnValue({
      data: { permissions: ["MANAGE_RECEIVABLES"] },
    });
  });

  it("renders nothing when permissions lack MANAGE_RECEIVABLES", () => {
    mockUseMe.mockReturnValue({
      data: { permissions: [] },
    });

    const { container } = render(<RecordPaymentForm packageId="pkg-1" currency="AZN" />);
    expect(container).toBeEmptyDOMElement();
  });

  it("shows the amount format message when amount is abc and reference is filled", () => {
    const { container } = render(<RecordPaymentForm packageId="pkg-1" currency="AZN" />);

    fireEvent.change(container.querySelector("#payment-amount")!, {
      target: { value: "abc" },
    });
    fireEvent.change(container.querySelector("#payment-reference")!, {
      target: { value: "REF-100" },
    });
    fireEvent.submit(container.querySelector("form")!);

    expect(screen.getByText(/Məbləğ düzgün formatda olmalıdır/)).toBeInTheDocument();
    expect(mockMutate).not.toHaveBeenCalled();
  });

  it("shows the reference message when reference is empty", () => {
    const { container } = render(<RecordPaymentForm packageId="pkg-1" currency="AZN" />);

    fireEvent.change(container.querySelector("#payment-amount")!, {
      target: { value: "12.50" },
    });
    fireEvent.change(container.querySelector("#payment-reference")!, {
      target: { value: "" },
    });
    fireEvent.submit(container.querySelector("form")!);

    expect(screen.getByText(/İstinad nömrəsi daxil edin/)).toBeInTheDocument();
    expect(mockMutate).not.toHaveBeenCalled();
  });

  it("calls mutate with exact decimal amount and omits note when empty", () => {
    const { container } = render(<RecordPaymentForm packageId="pkg-1" currency="AZN" />);

    fireEvent.change(container.querySelector("#payment-amount")!, {
      target: { value: "12.50" },
    });
    fireEvent.change(container.querySelector("#payment-reference")!, {
      target: { value: "REF-100" },
    });
    fireEvent.change(container.querySelector("#payment-entry-date")!, {
      target: { value: "2026-12-23" },
    });
    fireEvent.change(container.querySelector("#payment-note")!, {
      target: { value: "" },
    });
    fireEvent.submit(container.querySelector("form")!);

    expect(mockMutate).toHaveBeenCalledTimes(1);
    const body = mockMutate.mock.calls[0]?.[0];
    expect(body).toEqual({
      amount: "12.50",
      currency: "AZN",
      entry_date: expect.any(String),
      reference: "REF-100",
    });
    expect(Object.keys(body)).not.toContain("note");
  });
});
