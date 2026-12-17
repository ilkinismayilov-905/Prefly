import { ApiError } from "@payproof/api-client";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import { QueryError, stateKindFor } from "./query-error";

const err = (code: string, status: number) => new ApiError(code as never, "x", status);

test.each([
  [err("FORBIDDEN", 403), "forbidden"],
  [err("NOT_FOUND", 404), "notFound"],
  [err("VERSION_CONFLICT", 409), "conflict"],
  [err("RATE_LIMITED", 429), "rateLimited"],
  [err("NETWORK_ERROR", 0), "offline"],
  [err("INTERNAL", 500), "error"],
  [new Error("boom"), "error"],
])("%s maps to the %s state", (e, kind) => {
  expect(stateKindFor(e)).toBe(kind);
});

test("retry is offered for a conflict but not for a 403, and the error code is shown", async () => {
  const retry = vi.fn();
  const { rerender } = render(<QueryError error={err("VERSION_CONFLICT", 409)} onRetry={retry} />);
  expect(screen.getByText("VERSION_CONFLICT")).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "Yenidən cəhd edin" }));
  expect(retry).toHaveBeenCalledOnce();

  rerender(<QueryError error={err("FORBIDDEN", 403)} onRetry={retry} />);
  expect(screen.queryByRole("button")).not.toBeInTheDocument();
});
