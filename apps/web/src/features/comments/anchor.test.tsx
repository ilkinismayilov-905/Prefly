import { render, waitFor } from "@testing-library/react";
import { beforeEach, expect, test, vi } from "vitest";
import { focusComment, useCommentAnchor } from "./anchor";

beforeEach(() => {
  window.location.hash = "";
  Element.prototype.scrollIntoView = vi.fn();
});

function Thread({ ready }: { ready: boolean }) {
  useCommentAnchor(ready);
  return (
    <ul>
      <li id="comment-1" tabIndex={-1} />
      <li id="other" tabIndex={-1} />
    </ul>
  );
}

test("a #comment-<id> in the URL scrolls to and focuses that comment once the thread is ready", async () => {
  window.location.hash = "#comment-1";
  const { container, rerender } = render(<Thread ready={false} />);
  expect(document.activeElement).toBe(document.body);
  rerender(<Thread ready />);
  await waitFor(() => expect(document.activeElement).toBe(container.querySelector("#comment-1")));
  expect(Element.prototype.scrollIntoView).toHaveBeenCalledWith({ block: "center" });
});

test("only comment anchors are followed", () => {
  const { container } = render(<Thread ready />);
  expect(focusComment("other")).toBe(false);
  expect(focusComment("comment-404")).toBe(false);
  expect(container.contains(document.activeElement)).toBe(false);
});
