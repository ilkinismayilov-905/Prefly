import { mockIds } from "@payproof/mocks";
import { screen } from "@testing-library/react";
import { beforeEach, expect, test, vi } from "vitest";
import { setToken } from "@/lib/auth";
import { renderWithQuery } from "@/test/render";
import { OverviewScreen } from "./queue-screen";

vi.mock("next/navigation", () => ({
  useSearchParams: () => new URLSearchParams(""),
  useRouter: () => ({ push: vi.fn(), replace: vi.fn() }),
}));
beforeEach(() => setToken(null));

const as = async (user: string) => {
  setToken(`mock.${mockIds.user(user)}`);
  renderWithQuery(<OverviewScreen />);
  await screen.findByText(/vəziyyəti/);
};

test("the operator sees their own links above the queue", async () => {
  await as("u1");
  expect(await screen.findByRole("region", { name: "Mənim işim" })).toBeVisible();
  expect(screen.queryByRole("region", { name: "İlkin təsdiq növbəsi" })).toBeNull();
});

test("the approver sees the approval queue; the mock has no metrics, so none are invented", async () => {
  await as("u2");
  expect(await screen.findByRole("region", { name: "İlkin təsdiq növbəsi" })).toBeVisible();
  expect(screen.getByText("Göstəricilər hələ yüklənməyib.")).toBeVisible();
  expect(screen.queryByRole("region", { name: "Bloklanmış paketlər" })).toBeNull();
});

test("the auditor sees the read-only audit summary", async () => {
  await as("u5");
  expect(await screen.findByRole("region", { name: "Son dəyişikliklər" })).toBeVisible();
  expect(screen.queryByRole("region", { name: "Mənim işim" })).toBeNull();
});
