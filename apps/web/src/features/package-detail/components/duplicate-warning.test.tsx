import type { Schemas } from "@payproof/api-client";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import { DuplicateWarning } from "./duplicate-warning";

const match = (over: Partial<Schemas["DuplicateMatch"]> = {}): Schemas["DuplicateMatch"] => ({
  package_id: "11111111-1111-4111-8111-111111111111",
  invoice_number: "INV-1001",
  status: "NEEDS_REVIEW",
  version_no: 2,
  hard: false,
  reasons: ["SAME_AMOUNT_AND_DATE"],
  ...over,
});
const hard = match({ hard: true, reasons: ["SAME_FILE"] });

test("no matches renders nothing", () => {
  const { container } = render(<DuplicateWarning matches={[]} canDismiss onDismiss={() => {}} />);
  expect(container).toBeEmptyDOMElement();
});

test("hard match: alert, no way to dismiss", () => {
  render(<DuplicateWarning matches={[hard]} canDismiss onDismiss={() => {}} />);
  expect(screen.getByRole("alert")).toHaveTextContent("Eyni faktura artıq sistemdədir");
  expect(screen.queryByRole("textbox")).not.toBeInTheDocument();
  expect(screen.queryByRole("button")).not.toBeInTheDocument();
  expect(screen.getByText("Eyni fayl")).toBeInTheDocument();
});

test("soft match: dismiss needs 10 characters and sends the trimmed reason", async () => {
  const user = userEvent.setup();
  const onDismiss = vi.fn();
  render(<DuplicateWarning matches={[match()]} canDismiss onDismiss={onDismiss} />);
  expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  const button = screen.getByRole("button", { name: "Təkrar deyil, bağla" });
  expect(button).toBeDisabled();
  const box = screen.getByRole("textbox", { name: "Təkrar olmadığının səbəbi" });
  await user.type(box, "qısa");
  expect(button).toBeDisabled();
  expect(screen.getByText("Səbəb ən azı 10 simvol olmalıdır.")).toBeInTheDocument();
  await user.type(box, "  fərqli sifariş  ");
  expect(button).toBeEnabled();
  await user.click(button);
  expect(onDismiss).toHaveBeenCalledWith("qısa  fərqli sifariş");
});

test("soft match without permission: no form", () => {
  render(<DuplicateWarning matches={[match()]} onDismiss={() => {}} />);
  expect(screen.queryByRole("textbox")).not.toBeInTheDocument();
  expect(screen.queryByRole("button")).not.toBeInTheDocument();
});

test("failure and saving states", () => {
  render(
    <DuplicateWarning matches={[match()]} canDismiss onDismiss={() => {}} dismissing failed />,
  );
  expect(screen.getByText("Xəbərdarlığı bağlamaq alınmadı. Yenidən cəhd edin.")).toBeVisible();
  expect(screen.getByRole("button", { name: "Saxlanılır…" })).toBeDisabled();
});

test("dismissed: shows the reason and who, keeps the list, no form", () => {
  const dismissal = {
    reason: "Fərqli sifariş üçündür",
    by: { id: "u", full_name: "Aygün Əliyeva", title: "Operator", role: "operator" },
    at: "2026-01-01T00:00:00Z",
  } as Schemas["DuplicateReview"]["dismissal"];
  render(
    <DuplicateWarning matches={[match()]} dismissal={dismissal} canDismiss onDismiss={() => {}} />,
  );
  expect(screen.getByText("Bağlanıb: Fərqli sifariş üçündür (Aygün Əliyeva)")).toBeInTheDocument();
  expect(screen.queryByRole("textbox")).not.toBeInTheDocument();
  expect(screen.getByRole("link")).toBeInTheDocument();
});

test("each match links to its package with version and status", () => {
  const other = match({ package_id: "22222222-2222-4222-8222-222222222222", invoice_number: null });
  render(<DuplicateWarning matches={[match(), other]} />);
  const links = screen.getAllByRole("link");
  expect(links[0]).toHaveAttribute("href", "/packages/11111111-1111-4111-8111-111111111111");
  expect(links[0]).toHaveTextContent("INV-1001 paketini aç");
  expect(links[1]).toHaveAttribute("href", "/packages/22222222-2222-4222-8222-222222222222");
  expect(screen.getAllByText(/v2/)).toHaveLength(2);
});
