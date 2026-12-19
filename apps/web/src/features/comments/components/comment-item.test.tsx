import type { Schemas } from "@payproof/api-client";
import { mockIds } from "@payproof/mocks";
import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, test } from "vitest";
import { setToken } from "@/lib/auth";
import { renderWithQuery } from "@/test/render";
import { CommentItem } from "./comment-item";

const u1 = mockIds.user("u1");
beforeEach(() => setToken(`mock.${u1}`));

const comment: Schemas["Comment"] = {
  id: "0193a000-0000-7000-8011-000000000001",
  package_id: mockIds.pkg("pkg_1042"),
  package_version: 2,
  target: { type: "ISSUE", rule_id: "R-001", field_path: null, task_id: null },
  parent_id: null,
  author: { id: u1, full_name: "Aygün Məmmədova", title: "Operator", role: "operator" },
  body: "PO nömrəsi çatışmır",
  mentions: [],
  created_at: "2026-12-19T08:00:00Z",
  edited_at: "2026-12-19T08:05:00Z",
  hidden_at: null,
  hidden_by: null,
  hidden_reason: null,
};
const view = (meId: string | undefined, canComment: boolean, canModerate = false) =>
  renderWithQuery(
    <ul>
      <CommentItem
        comment={comment}
        packageId={comment.package_id}
        meId={meId}
        canComment={canComment}
        canModerate={canModerate}
        onReply={() => {}}
      />
    </ul>,
  );
const buttons = () => screen.queryAllByRole("button").map((b) => b.textContent);

test("shows author, time, version and what the comment is bound to; the li is the anchor", () => {
  view(u1, true);
  const item = screen.getByRole("listitem");
  expect(item).toHaveAttribute("id", `comment-${comment.id}`);
  expect(item).toHaveTextContent("Aygün Məmmədova");
  expect(item).toHaveTextContent("19.12.2026, 12:00");
  expect(item).toHaveTextContent("v2");
  expect(item).toHaveTextContent("Problem: Məcburi sifariş nömrəsi (PO)");
  expect(item).toHaveTextContent("(redaktə olunub)");
});

test("the author edits and hides; someone else only replies; a moderator also hides", () => {
  const { unmount } = view(u1, true);
  expect(buttons()).toEqual(["Cavab ver", "Redaktə et", "Gizlət"]);
  unmount();
  const other = view("u2", true);
  expect(buttons()).toEqual(["Cavab ver"]);
  other.unmount();
  view("u2", true, true);
  expect(buttons()).toEqual(["Cavab ver", "Gizlət"]);
});

test("without COMMENT (auditor) there are no controls at all", () => {
  view(u1, false);
  expect(buttons()).toEqual([]);
});

test("Redaktə et swaps the text for the editor", async () => {
  view(u1, true);
  await userEvent.click(screen.getByRole("button", { name: "Redaktə et" }));
  expect(screen.getByRole("combobox")).toHaveValue("PO nömrəsi çatışmır");
});
