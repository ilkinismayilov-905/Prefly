import { useEffect } from "react";

/** Scrolls to and focuses `comment-<id>` (the deep link anchor of a notification). */
export function focusComment(anchor: string): boolean {
  const el = anchor.startsWith("comment-") ? document.getElementById(anchor) : null;
  if (!el) return false;
  el.scrollIntoView({ block: "center" });
  el.focus({ preventScroll: true });
  return true;
}

/** Once the thread is rendered, a `#comment-<id>` in the URL puts the reader on that comment. */
export function useCommentAnchor(ready: boolean) {
  useEffect(() => {
    if (!ready) return;
    const go = () => focusComment(window.location.hash.slice(1));
    go();
    window.addEventListener("hashchange", go);
    return () => window.removeEventListener("hashchange", go);
  }, [ready]);
}
