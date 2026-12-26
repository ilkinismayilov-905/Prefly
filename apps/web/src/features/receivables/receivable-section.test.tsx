import { ApiError } from "@payproof/api-client";
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { useReceivable } from "./queries";
import { ReceivableSection } from "./receivable-section";

vi.mock("@/features/auth", () => ({
  useMe: () => ({ data: { permissions: [] } }),
}));

vi.mock("./queries", () => ({
  useReceivable: vi.fn(),
  useReverseEntry: () => ({
    mutate: vi.fn(),
    isPending: false,
    isError: false,
    error: null,
  }),
  useRecordPayment: () => ({
    mutate: vi.fn(),
    isPending: false,
    isError: false,
    error: null,
  }),
}));

vi.mock("./reminder-preview", () => ({ ReminderPreview: () => null }));

vi.mock("./balance-panel", () => ({
  BalancePanel: ({ receivable }: { receivable: { amount: string } }) => (
    <div data-testid="balance-panel">{receivable.amount}</div>
  ),
}));

const mockUseReceivable = vi.mocked(useReceivable);

function setQueryState(state: {
  data?: unknown;
  error?: unknown;
  isError?: boolean;
  isLoading?: boolean;
}) {
  mockUseReceivable.mockReturnValue({
    data: undefined,
    error: null,
    isError: false,
    isLoading: false,
    ...state,
  } as ReturnType<typeof useReceivable>);
}

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

describe("ReceivableSection", () => {
  it("renders a loading section with aria-busy true", () => {
    setQueryState({ isLoading: true });

    const { container } = render(<ReceivableSection packageId="pkg-1" packageStatus="EXPORTED" />);
    const section = container.querySelector("section");

    expect(section).not.toBeNull();
    expect(section?.getAttribute("aria-busy")).toBe("true");
  });

  it("renders nothing when useReceivable returns a 404 ApiError", () => {
    const error = Object.assign(Object.create(ApiError.prototype), {
      status: 404,
      message: "Not found",
    }) as ApiError;
    setQueryState({ error, isError: true });

    const { container } = render(<ReceivableSection packageId="pkg-1" packageStatus="EXPORTED" />);

    expect(container.firstChild).toBeNull();
  });

  it("renders an alert message on generic error", () => {
    setQueryState({ error: new Error("Request failed"), isError: true });

    render(<ReceivableSection packageId="pkg-1" packageStatus="EXPORTED" />);
    const alert = screen.getByRole("alert");

    expect(alert.textContent).toContain("Balans məlumatlarını yükləmək mümkün olmadı.");
  });

  it("renders the balance panel with the amount string on success", () => {
    setQueryState({
      data: {
        amount: "125.50",
        balance: { amount: "125.50", currency: "AZN" },
      },
    });

    render(<ReceivableSection packageId="pkg-1" packageStatus="EXPORTED" />);

    expect(screen.getByTestId("balance-panel").textContent).toBe("125.50");
  });

  it("renders nothing and disables the query when packageStatus is DRAFT", () => {
    setQueryState({});

    const { container } = render(<ReceivableSection packageId="pkg-1" packageStatus="DRAFT" />);
    const secondArg = mockUseReceivable.mock.lastCall?.[1];
    const enabled =
      typeof secondArg === "boolean"
        ? secondArg
        : (secondArg as { enabled?: boolean } | undefined)?.enabled;

    expect(container.firstChild).toBeNull();
    expect(enabled).toBe(false);
  });
});
