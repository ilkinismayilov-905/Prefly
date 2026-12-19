import { ApiError, unwrap } from "@payproof/api-client";
import { mockIds } from "@payproof/mocks";
import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, test, vi } from "vitest";
import { api } from "@/lib/api";
import { setToken } from "@/lib/auth";
import { renderWithQuery } from "@/test/render";
import { RejectDialog } from "./reject-dialog";

const run = vi.hoisted(() => ({ fn: vi.fn(), error: null as unknown }));
vi.mock("../decisions", async (orig) => {
  const real = await orig<typeof import("../decisions")>();
  return {
    ...real,
    useRejectPackage: (id: string) => ({
      ...real.useRejectPackage(id),
      mutate: run.fn,
      error: run.error,
    }),
  };
});

beforeEach(() => {
  setToken(`mock.${mockIds.user("u2")}`);
  run.fn.mockReset();
  run.error = null;
});

async function open() {
  const pkg = await unwrap(
    api.GET("/v1/packages/{package_id}", {
      params: { path: { package_id: mockIds.pkg("pkg_1038") } },
    }),
  );
  renderWithQuery(<RejectDialog pkg={pkg} open onOpenChange={vi.fn()} />);
  return pkg;
}

test("a reason of at least 5 characters is required before anything is sent", async () => {
  const pkg = await open();
  await userEvent.type(screen.getByLabelText("Səbəb"), "yox");
  await userEvent.click(screen.getByRole("button", { name: "Rədd et" }));
  expect(screen.getByText("Səbəb ən azı 5 simvol olmalıdır.")).toBeVisible();
  expect(run.fn).not.toHaveBeenCalled();
  await userEvent.type(screen.getByLabelText("Səbəb"), "ləndi");
  await userEvent.click(screen.getByRole("button", { name: "Rədd et" }));
  expect(run.fn.mock.calls[0]![0]).toEqual({
    expected_version: pkg.version,
    expected_requirement_set_version: pkg.requirement_set.version,
    reason: "yoxləndi",
  });
});

test("the outcome is stated and a separation-of-duties 403 is explained in Azerbaijani", async () => {
  run.error = new ApiError("FORBIDDEN", "x", 403, { reason: "SEPARATION_OF_DUTIES" });
  await open();
  expect(screen.getByText(/bu versiya təsdiq və ixrac edilmir/i)).toBeVisible();
  expect(screen.getByRole("alert")).toHaveTextContent("Qərar ayrı şəxs tərəfindən verilməlidir");
});
