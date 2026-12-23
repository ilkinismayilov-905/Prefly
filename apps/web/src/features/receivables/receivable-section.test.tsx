import { ApiError } from "@payproof/api-client";
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { useReceivable } from "./queries";
import { ReceivableSection } from "./receivable-section";

vi.mock("./queries", () => ({
  useReceivable: vi.fn(),
}));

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

    const { container } = render(<ReceivableSection packageId="pkg-1" />);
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

    const { container } = render(<ReceivableSection packageId="pkg-1" />);

    expect(container.firstChild).toBeNull();
  });

  it("renders an alert message on generic error", () => {
    setQueryState({ error: new Error("Request failed"), isError: true });

    render(<ReceivableSection packageId="pkg-1" />);
    const alert = screen.getByRole("alert");

    expect(alert.textContent).toContain("Balans məlumatlarını yükləmək mümkün olmadı.");
  });

  it("renders the balance panel with the amount string on success", () => {
    setQueryState({ data: { amount: "125.50" } });

    render(<ReceivableSection packageId="pkg-1" />);

    expect(screen.getByTestId("balance-panel").textContent).toBe("125.50");
  });
});
