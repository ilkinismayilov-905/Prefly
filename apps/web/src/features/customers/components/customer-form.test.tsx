import { mockIds } from "@payproof/mocks";
import { server } from "@payproof/mocks/node";
import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { delay, http, HttpResponse } from "msw";
import { beforeEach, expect, test, vi } from "vitest";
import { setToken } from "@/lib/auth";
import { renderWithQuery } from "@/test/render";
import { CustomerForm } from "./customer-form";

const toast = vi.hoisted(() => ({ success: vi.fn(), info: vi.fn(), error: vi.fn() }));
vi.mock("sonner", () => ({ toast }));

beforeEach(() => {
  setToken(`mock.${mockIds.user("u1")}`);
  Object.values(toast).forEach((f) => f.mockReset());
});

const customer = {
  id: mockIds.customer("c1"),
  name: "A Holding",
  external_id: "EXT-1",
  voen: "1234567890",
  current_requirements: null,
  contact_name: "Aygün",
  contact_phone: "+994501112233",
  finance_email: "a@example.az",
  payment_term_days: 30,
  archived_at: null,
};

function open(edit = false) {
  const onOpenChange = vi.fn();
  const onSaved = vi.fn();
  renderWithQuery(
    <CustomerForm
      customer={edit ? customer : undefined}
      open
      onOpenChange={onOpenChange}
      onSaved={onSaved}
    />,
  );
  return { onOpenChange, onSaved };
}
const type = (label: string, text: string) =>
  userEvent.type(screen.getByRole("textbox", { name: label }), text);
const save = () => userEvent.click(screen.getByRole("button", { name: "Saxla" }));

/** Records request bodies and answers with the saved customer. */
function record(method: "post" | "patch", status = 200) {
  const bodies: Record<string, unknown>[] = [];
  const path = method === "post" ? "*/v1/customers" : "*/v1/customers/:id";
  server.use(
    http[method](path, async ({ request }) => {
      bodies.push((await request.json()) as Record<string, unknown>);
      return HttpResponse.json({ ...customer, name: "Yeni MMC" }, { status });
    }),
  );
  return bodies;
}
const fail = (status: number, code: string, details: object, message = "Xəta mətni") =>
  HttpResponse.json({ error: { code, message, details } }, { status });

test("invalid fields show messages and nothing is sent", async () => {
  const bodies = record("post", 201);
  open();
  await type("Ad", "X");
  await type("VÖEN", "123");
  await type("Maliyyə e-poçtu", "yanlis");
  await type("Ödəniş müddəti (gün)", "400");
  await save();
  expect(screen.getByText("VÖEN 10 rəqəmdən ibarət olmalıdır.")).toBeInTheDocument();
  expect(screen.getByText("E-poçt ünvanı düzgün deyil.")).toBeInTheDocument();
  expect(screen.getByText("0 – 365 arası tam ədəd yazın.")).toBeInTheDocument();
  expect(screen.getByRole("textbox", { name: "VÖEN" })).toHaveAttribute("aria-invalid", "true");
  expect(bodies).toHaveLength(0);
});

test("an empty name is refused", async () => {
  open();
  await save();
  expect(screen.getByText("Ad yazın.")).toBeInTheDocument();
});

test("create sends only the filled fields, then toasts, reports and closes", async () => {
  const bodies = record("post", 201);
  const { onOpenChange, onSaved } = open();
  await type("Ad", "Yeni MMC");
  await type("VÖEN", "9876543210");
  await type("Telefon", "+994");
  await save();
  await waitFor(() => expect(onOpenChange).toHaveBeenCalledWith(false));
  expect(bodies).toEqual([{ name: "Yeni MMC", voen: "9876543210", contact_phone: "+994" }]);
  expect(toast.success).toHaveBeenCalledWith("Yeni MMC əlavə olundu.");
  expect(onSaved).toHaveBeenCalledWith(expect.objectContaining({ name: "Yeni MMC" }));
});

test("edit sends only changed fields; a cleared optional field becomes null", async () => {
  const bodies = record("patch");
  const { onOpenChange } = open(true);
  const name = screen.getByRole("textbox", { name: "Ad" });
  await userEvent.clear(name);
  await userEvent.type(name, "A Holding MMC");
  await userEvent.clear(screen.getByRole("textbox", { name: "Əlaqə şəxsi" }));
  await save();
  await waitFor(() => expect(onOpenChange).toHaveBeenCalledWith(false));
  expect(bodies).toEqual([{ name: "A Holding MMC", contact_name: null }]);
  expect(toast.success).toHaveBeenCalledWith("Profil yadda saxlanıldı.");
});

test("an unchanged edit says so and does not call the API", async () => {
  const bodies = record("patch");
  const { onOpenChange } = open(true);
  await save();
  expect(toast.info).toHaveBeenCalledWith("Dəyişiklik yoxdur.");
  expect(bodies).toHaveLength(0);
  expect(onOpenChange).not.toHaveBeenCalled();
});

test("a duplicate VÖEN asks first, then retries with the confirm flag", async () => {
  const bodies: Record<string, unknown>[] = [];
  server.use(
    http.post("*/v1/customers", async ({ request }) => {
      const body = (await request.json()) as Record<string, unknown>;
      bodies.push(body);
      return body.confirm_duplicate_voen
        ? HttpResponse.json({ ...customer, name: "Yeni MMC" }, { status: 201 })
        : fail(409, "DUPLICATE_VOEN", { existing: [{ id: customer.id, name: "A Holding" }] });
    }),
  );
  const { onOpenChange } = open();
  await type("Ad", "Yeni MMC");
  await type("VÖEN", "1234567890");
  await save();
  const dialog = await screen.findByRole("alertdialog");
  expect(dialog).toHaveTextContent("Bu VÖEN ilə müştəri artıq var");
  expect(dialog).toHaveTextContent("A Holding");
  await userEvent.click(screen.getByRole("button", { name: "Yenə də saxla" }));
  await waitFor(() => expect(onOpenChange).toHaveBeenCalledWith(false));
  expect(bodies).toEqual([
    { name: "Yeni MMC", voen: "1234567890" },
    { name: "Yeni MMC", voen: "1234567890", confirm_duplicate_voen: true },
  ]);
});

test("a taken external ID is shown on that field", async () => {
  server.use(
    http.post("*/v1/customers", () =>
      fail(422, "VALIDATION_ERROR", { fields: { external_id: "taken" } }),
    ),
  );
  const { onOpenChange } = open();
  await type("Ad", "Yeni MMC");
  await type("VÖEN", "9876543210");
  await type("Xarici ID", "EXT-1");
  await save();
  expect(await screen.findByText("Bu xarici ID artıq başqa müştəridədir.")).toBeInTheDocument();
  expect(screen.getByRole("textbox", { name: "Xarici ID" })).toHaveAttribute(
    "aria-invalid",
    "true",
  );
  expect(onOpenChange).not.toHaveBeenCalled();
});

test("another API error is shown in an alert inside the dialog", async () => {
  server.use(
    http.patch("*/v1/customers/:id", () =>
      fail(409, "CUSTOMER_ARCHIVED", {}, "Arxivlənmiş müştəri dəyişdirilə bilməz."),
    ),
  );
  open(true);
  await type("Ad", "!");
  await save();
  expect(await screen.findByRole("alert")).toHaveTextContent(
    "Arxivlənmiş müştəri dəyişdirilə bilməz.",
  );
});

test("while saving the button shows the saving label and is disabled", async () => {
  server.use(
    http.post("*/v1/customers", async () => {
      await delay(150);
      return HttpResponse.json(customer, { status: 201 });
    }),
  );
  open();
  await type("Ad", "Yeni MMC");
  await type("VÖEN", "9876543210");
  await save();
  const busy = await screen.findByRole("button", { name: "Saxlanılır…" });
  expect(busy).toBeDisabled();
  await waitFor(() => expect(toast.success).toHaveBeenCalled());
});
