import type { Schemas } from "@payproof/api-client";
import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import { packageKeys } from "@/features/packages";
import { renderWithQuery, testQueryClient } from "@/test/render";
import { useApprovalFlow } from "./approval-flow";

const sent = vi.hoisted(() => vi.fn());
// the dialog submits once and reports the server's 409 at once
vi.mock("./approve-dialog", () => ({
  ApproveDialog: ({ onConflict }: { onConflict: () => void }) => {
    sent();
    onConflict();
    return null;
  },
}));

const pkg = {
  id: "p1",
  invoice_number: "INV-1",
  version: 1,
  exports: [],
  permissions: { can_approve: true, can_export: true },
} as unknown as Schemas["PackageDetail"];

function Flow() {
  const { actions, dialogs } = useApprovalFlow(pkg);
  return (
    <>
      <button onClick={actions.onApprove}>təsdiqlə</button>
      {dialogs}
    </>
  );
}

test("after a 409 the decision is not sent again: the user refreshes and decides anew", async () => {
  const client = testQueryClient();
  const invalidate = vi.spyOn(client, "invalidateQueries");
  renderWithQuery(<Flow />, client);
  await userEvent.click(screen.getByRole("button", { name: "təsdiqlə" }));
  await screen.findByRole("alertdialog");
  expect(sent).toHaveBeenCalledOnce(); // the approve dialog gave way to the conflict dialog
  await userEvent.click(screen.getByRole("button", { name: "Yenilə" }));
  await waitFor(() =>
    expect(invalidate).toHaveBeenCalledWith({ queryKey: packageKeys.detail("p1") }),
  );
  expect(sent).toHaveBeenCalledOnce(); // nothing replayed the old decision
});
