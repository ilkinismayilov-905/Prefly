import { ApiError, type Schemas } from "@payproof/api-client";
import { render, screen } from "@testing-library/react";
import { expect, test } from "vitest";
import { commentError } from "../queries";
import { CommentBody, splitMentions } from "./comment-body";

const user = { id: "u2", full_name: "Rəşad Əliyev", title: "Təsdiqçi", role: "approver" } as const;
const comment = (over: Partial<Schemas["Comment"]> = {}): Schemas["Comment"] => ({
  id: "c1",
  package_id: "p1",
  package_version: 1,
  target: { type: "PACKAGE", rule_id: null, field_path: null, task_id: null },
  parent_id: null,
  author: user,
  body: "Salam",
  mentions: [],
  created_at: "2026-12-19T08:00:00Z",
  edited_at: null,
  hidden_at: null,
  hidden_by: null,
  hidden_reason: null,
  ...over,
});

test("markup in a comment is displayed as text, never parsed", () => {
  const evil = '<script>alert(1)</script><img src=x onerror="alert(2)"> [a](javascript:alert(3))';
  const { container } = render(<CommentBody comment={comment({ body: evil })} />);
  expect(container.textContent).toBe(evil);
  expect(container.querySelector("script, img, a")).toBeNull();
});

test("a URL stays text and a mention is only highlighted", () => {
  const { container } = render(
    <CommentBody comment={comment({ body: "@Rəşad Əliyev bax https://x.az", mentions: [user] })} />,
  );
  expect(container.querySelector("a")).toBeNull();
  expect(container.querySelector("b")).toHaveTextContent("@Rəşad Əliyev");
  expect(splitMentions("a @B c", ["B"]).map((p) => p.text)).toEqual(["a ", "@B", " c"]);
});

test("a hidden comment shows a placeholder; the reason only when the server sent it", () => {
  const hidden = { hidden_at: "2026-12-19T09:00:00Z", body: null };
  const { rerender } = render(<CommentBody comment={comment(hidden)} />);
  expect(screen.getByText("Bu şərh gizlədilib.")).toBeInTheDocument();
  expect(screen.queryByText(/Səbəb/)).toBeNull();
  rerender(<CommentBody comment={comment({ ...hidden, hidden_reason: "Səhv məlumat" })} />);
  expect(screen.getByText(/Səbəb: Səhv məlumat/)).toBeInTheDocument();
});

test("422 reasons get Azerbaijani messages", () => {
  const err = (reason: string) => new ApiError("VALIDATION_ERROR", "server", 422, { reason });
  expect(commentError(err("MENTION_NOT_ALLOWED"))).toMatch(/baxa bilmir/);
  expect(commentError(err("COMMENT_HIDDEN"))).toMatch(/gizlədilmiş/i);
  expect(commentError(err("OTHER"))).toBe("server");
});
