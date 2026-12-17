import { stateText } from "@payproof/api-client/i18n";
import { fireEvent, render, screen } from "@testing-library/react";
import { expect, test, vi } from "vitest";
import { StatePage, type StateKind } from "./states";

const kinds: StateKind[] = ["forbidden", "notFound", "conflict", "rateLimited", "offline", "error"];

test.each(kinds)("%s renders its title and body", (kind) => {
  render(<StatePage kind={kind} />);
  expect(screen.getByRole("heading", { level: 2, name: stateText[kind].title })).toBeVisible();
  expect(screen.getByText(stateText[kind].body)).toBeVisible();
});

test("retry button only with onRetry, calls it once", () => {
  const { rerender } = render(<StatePage kind="offline" />);
  expect(screen.queryByRole("button")).toBeNull();
  const onRetry = vi.fn();
  rerender(<StatePage kind="offline" onRetry={onRetry} />);
  fireEvent.click(screen.getByRole("button", { name: stateText.retry }));
  expect(onRetry).toHaveBeenCalledTimes(1);
});

test("alert for error, status otherwise", () => {
  const { rerender } = render(<StatePage kind="error" />);
  expect(screen.getByRole("alert")).toBeInTheDocument();
  rerender(<StatePage kind="notFound" />);
  expect(screen.getByRole("status")).toBeInTheDocument();
  expect(screen.queryByRole("alert")).toBeNull();
});

test("shows the code when passed", () => {
  render(<StatePage kind="error" code="req_123" />);
  expect(screen.getByText("req_123")).toHaveClass("font-mono");
});
