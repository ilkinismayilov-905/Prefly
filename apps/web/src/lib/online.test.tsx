import { act, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { OfflineBanner } from "./online";

const setOnline = (value: boolean) => {
  vi.spyOn(window.navigator, "onLine", "get").mockReturnValue(value);
  act(() => {
    window.dispatchEvent(new Event(value ? "online" : "offline"));
  });
};

afterEach(() => vi.restoreAllMocks());

test("shows the offline banner while the browser is offline and hides it on return", () => {
  vi.spyOn(window.navigator, "onLine", "get").mockReturnValue(true);
  render(<OfflineBanner />);
  expect(screen.queryByRole("status")).not.toBeInTheDocument();

  setOnline(false);
  expect(screen.getByRole("status")).toHaveTextContent("İnternet bağlantısı yoxdur");

  setOnline(true);
  expect(screen.queryByRole("status")).not.toBeInTheDocument();
});
