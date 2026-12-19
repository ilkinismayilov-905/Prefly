import type { Schemas } from "@payproof/api-client";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import { GroupConfirm } from "./group-confirm";

const group: Schemas["UploadProposedGroup"] = {
  invoice_file_id: "i1",
  links: [],
  invoice_number: null,
  po_number: null,
  invoice_date: null,
  customer_id: null,
  customer_candidates: [],
  rule_set_version: null,
  missing: [],
  package_id: null,
};
const base = {
  group,
  files: [],
  customers: [{ id: "c1", label: "A MMC" }],
  users: [{ id: "u1", label: "Aygün" }],
  taken: new Set<string>(),
  pending: false,
  onChange: vi.fn(),
  onConfirm: vi.fn(),
};
const empty = { customer: "", owner: "", order: "", delivery: "" };

test("confirm stays disabled and explains why until customer and responsible are chosen", async () => {
  const onConfirm = vi.fn();
  const { rerender } = render(<GroupConfirm {...base} onConfirm={onConfirm} choice={empty} />);
  const button = screen.getByRole("button", { name: "Qrupu təsdiqlə və paketi yarat" });
  expect(button).toBeDisabled();
  expect(button).toHaveAccessibleDescription("Paketi yaratmaq üçün çatışmır: Müştəri, Məsul şəxs.");
  rerender(
    <GroupConfirm
      {...base}
      onConfirm={onConfirm}
      choice={{ ...empty, customer: "c1", owner: "u1" }}
    />,
  );
  expect(button).toBeEnabled();
  await userEvent.click(button);
  expect(onConfirm).toHaveBeenCalledOnce();
});

test("a confirmed group shows a link to its package and no controls", () => {
  render(<GroupConfirm {...base} group={{ ...group, package_id: "p1" }} choice={empty} />);
  expect(screen.getByRole("link", { name: "Paketi aç" })).toHaveAttribute("href", "/packages/p1");
  expect(screen.queryByRole("button")).toBeNull();
});

test("the outcome is announced politely", () => {
  render(
    <GroupConfirm
      {...base}
      choice={empty}
      message={{ text: "Paket yaradıldı, sənədlər emal olunur." }}
    />,
  );
  expect(screen.getByText(/Paket yaradıldı/)).toHaveAttribute("aria-live", "polite");
});
