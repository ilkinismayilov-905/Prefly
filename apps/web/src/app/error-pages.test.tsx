import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import RouteError from "./error";
import NotFound from "./not-found";

test("404 explains the missing page and links home", () => {
  render(<NotFound />);
  expect(screen.getByRole("heading", { name: "Səhifə tapılmadı" })).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "İcmala qayıt" })).toHaveAttribute("href", "/");
});

test("an unexpected error shows its digest and retries through reset", async () => {
  const reset = vi.fn();
  render(<RouteError error={Object.assign(new Error("x"), { digest: "d-123" })} reset={reset} />);
  expect(screen.getByRole("alert")).toHaveTextContent("Gözlənilməz xəta");
  expect(screen.getByText("d-123")).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "Yenidən cəhd edin" }));
  expect(reset).toHaveBeenCalledOnce();
});
