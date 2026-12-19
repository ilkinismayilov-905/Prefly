import { ApiError, unwrap } from "@payproof/api-client";
import { mockIds } from "@payproof/mocks";
import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, test, vi } from "vitest";
import { api } from "@/lib/api";
import { setToken } from "@/lib/auth";
import { renderWithQuery } from "@/test/render";
import { ReturnDialog } from "./return-dialog";

const mutate = vi.hoisted(() => ({ fn: vi.fn() }));
vi.mock("../decisions", async (orig) => {
  const real = await orig<typeof import("../decisions")>();
  return {
    ...real,
    useReturnForRevision: (id: string) => ({ ...real.useReturnForRevision(id), mutate: mutate.fn }),
  };
});

beforeEach(() => {
  setToken(`mock.${mockIds.user("u2")}`);
  mutate.fn.mockReset();
});

async function open() {
  const pkg = await unwrap(
    api.GET("/v1/packages/{package_id}", {
      params: { path: { package_id: mockIds.pkg("pkg_1038") } },
    }),
  );
  const onOpenChange = vi.fn();
  renderWithQuery(<ReturnDialog pkg={pkg} open onOpenChange={onOpenChange} />);
  return { pkg, onOpenChange };
}

test("every field is required: nothing is sent without reason, person and work", async () => {
  await open();
  await userEvent.click(screen.getByRole("button", { name: "Düzəlişə qaytar" }));
  expect(screen.getByText("Səbəb ən azı 5 simvol olmalıdır.")).toBeVisible();
  expect(screen.getByText("Məsul şəxsi seçin.")).toBeVisible();
  expect(screen.getByText("Tələb olunan iş ən azı 5 simvol olmalıdır.")).toBeVisible();
  expect(mutate.fn).not.toHaveBeenCalled();
});

test("sends the version the person saw with the full return", async () => {
  const { pkg } = await open();
  await userEvent.type(screen.getByLabelText("Səbəb"), "Miqdar uyğun deyil");
  const [who] = await screen.findAllByRole("option", { name: /—/ });
  await userEvent.selectOptions(screen.getByLabelText("Məsul şəxs"), who!);
  await userEvent.type(screen.getByLabelText("Tələb olunan iş"), "Yeni akt yükləyin");
  await userEvent.click(screen.getByRole("button", { name: "Düzəlişə qaytar" }));
  expect(mutate.fn.mock.calls[0]![0]).toMatchObject({
    expected_version: pkg.version,
    expected_requirement_set_version: pkg.requirement_set.version,
    reason: "Miqdar uyğun deyil",
    required_work: "Yeni akt yükləyin",
  });
});

test("a 409 stops the dialog until the latest version is opened", async () => {
  mutate.fn.mockImplementation((_v, o: { onError: (e: ApiError) => void }) =>
    o.onError(new ApiError("VERSION_CONFLICT", "stale", 409)),
  );
  await open();
  await userEvent.type(screen.getByLabelText("Səbəb"), "Miqdar uyğun deyil");
  await userEvent.selectOptions(
    screen.getByLabelText("Məsul şəxs"),
    (await screen.findAllByRole("option", { name: /—/ }))[0]!,
  );
  await userEvent.type(screen.getByLabelText("Tələb olunan iş"), "Yeni akt yükləyin");
  await userEvent.click(screen.getByRole("button", { name: "Düzəlişə qaytar" }));
  expect(screen.getByRole("alert")).toHaveTextContent("Paket dəyişdi — qərar dayandırıldı");
  mutate.fn.mockClear();
  await userEvent.click(screen.getByRole("button", { name: "Düzəlişə qaytar" }));
  expect(mutate.fn).not.toHaveBeenCalled();
});
