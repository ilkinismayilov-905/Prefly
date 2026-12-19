import type { Schemas } from "@payproof/api-client";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import { PackageActions, type ApprovalActions } from "./package-actions";

const can = { onApprove: vi.fn(), onExport: vi.fn() };
const APPROVER = { approve: true, export: true };
const ui = (
  status: Schemas["PackageStatus"],
  pending = false,
  allowed: Partial<ApprovalActions> = can,
  role = APPROVER,
  edit = true,
) =>
  render(
    <PackageActions
      status={status}
      role={role}
      recheck={edit ? { onClick: () => {}, pending } : undefined}
      onUpload={edit ? () => {} : undefined}
      approval={{ onReExport: vi.fn(), onReport: vi.fn(), pending: false, ...allowed }}
    />,
  );
const names = () => screen.getAllByRole("button").map((b) => b.textContent);

test.each([
  ["READY_FOR_APPROVAL", "Təsdiqlə"],
  ["APPROVED_READY", "İxrac et"],
  ["EXPORTED", "Manifesti yenidən yüklə"],
] as const)("%s → primary action %s", (status, primary) => {
  ui(status);
  expect(names()).toEqual(["Yenidən yoxla", "Sənəd yüklə", "Daxili hesabat", primary]);
});

test.each(["NEEDS_FIX", "NEEDS_REVIEW", "PROCESSING"] as const)(
  "%s → approval is visibly blocked, with the reason",
  (status) => {
    ui(status);
    const approve = screen.getByRole("button", { name: "Təsdiqlə" });
    expect(approve).toHaveAttribute("aria-disabled", "true");
    expect(approve).toHaveAccessibleDescription(/Bloklayan yoxlamalar var|Sənədlər emal olunur/);
  },
);

test("approver and export roles open their dialogs", async () => {
  ui("READY_FOR_APPROVAL");
  await userEvent.click(screen.getByRole("button", { name: "Təsdiqlə" }));
  expect(can.onApprove).toHaveBeenCalled();
});

test("an operator does not get an approve button, only who decides", () => {
  ui("READY_FOR_APPROVAL", false, {}, { approve: false, export: true });
  expect(screen.queryByRole("button", { name: "Təsdiqlə" })).toBeNull();
  expect(screen.getByText("Təsdiqçinin qərarını gözləyir")).toBeVisible();
});

test("an approver whose state does not allow it sees approval closed and explained", () => {
  ui("READY_FOR_APPROVAL", false, {});
  const approve = screen.getByRole("button", { name: "Təsdiqlə" });
  expect(approve).toHaveAttribute("aria-disabled", "true");
  expect(approve).not.toBeDisabled(); // stays in the tab order, so the reason can be read
});

test("a view-only role gets the report and nothing that changes the package", () => {
  for (const status of ["NEEDS_REVIEW", "READY_FOR_APPROVAL", "APPROVED_READY"] as const) {
    const { unmount } = ui(status, false, {}, { approve: false, export: false }, false);
    expect(names()).toEqual(["Daxili hesabat"]);
    unmount();
  }
});

test("approve, return and reject are three separate buttons for the approver", async () => {
  const onReturn = vi.fn();
  const onReject = vi.fn();
  ui("READY_FOR_APPROVAL", false, { ...can, onReturn, onReject });
  expect(names().slice(-3)).toEqual(["Düzəlişə qaytar", "Rədd et", "Təsdiqlə"]);
  await userEvent.click(screen.getByRole("button", { name: "Rədd et" }));
  expect(onReject).toHaveBeenCalledOnce();
  expect(onReturn).not.toHaveBeenCalled();
});

test("without the permission neither return nor reject is shown", () => {
  ui("READY_FOR_APPROVAL", false, {}, { approve: false, export: true });
  expect(screen.queryByRole("button", { name: /qaytar|Rədd/ })).toBeNull();
});

test("re-check shows its progress", () => {
  ui("NEEDS_FIX", true);
  expect(screen.getByRole("button", { name: "Yoxlanılır…" })).toHaveAttribute(
    "aria-disabled",
    "true",
  );
});
