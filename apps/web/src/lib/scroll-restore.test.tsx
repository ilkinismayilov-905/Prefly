import { act, render } from "@testing-library/react";
import { beforeEach, expect, test, vi } from "vitest";
import { saveScroll, savedScroll, useScrollRestore } from "./scroll-restore";

const nav = vi.hoisted(() => ({ path: "/packages", search: "status=NEEDS_FIX" }));
vi.mock("next/navigation", () => ({
  usePathname: () => nav.path,
  useSearchParams: () => new URLSearchParams(nav.search),
}));

function Probe() {
  useScrollRestore();
  return <main id="content" />;
}

beforeEach(() => {
  sessionStorage.clear();
  nav.path = "/packages";
  nav.search = "status=NEEDS_FIX";
});

test("remembers the offset per URL, zero for an unknown one", () => {
  saveScroll("/packages?a=1", 420.4);
  expect(savedScroll("/packages?a=1")).toBe(420);
  expect(savedScroll("/packages?b=2")).toBe(0);
});

test("restores the saved offset on Back/Forward but not on a fresh link", () => {
  saveScroll("/packages?status=NEEDS_FIX", 300);
  const { rerender } = render(<Probe />);
  const content = document.getElementById("content")!;
  Object.defineProperty(content, "scrollHeight", { value: 2000, configurable: true });
  content.scrollTop = 0;

  nav.search = "status=NEEDS_REVIEW";
  rerender(<Probe />); // a link: stays at the top
  expect(content.scrollTop).toBe(0);

  act(() => {
    window.dispatchEvent(new PopStateEvent("popstate"));
  });
  nav.search = "status=NEEDS_FIX";
  rerender(<Probe />); // history traversal: back to the saved place
  expect(content.scrollTop).toBe(300);
});
