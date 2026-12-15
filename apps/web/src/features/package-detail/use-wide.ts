import { useCallback, useEffect, useState } from "react";

/**
 * Whether an element is at least `min` px wide (ResizeObserver), so a screen can choose its
 * layout by the space it really has — the sidebar may be open or collapsed. Returns a callback
 * ref: the element may mount only after loading, which a ref object would not report.
 */
export function useWide(min: number): [(el: HTMLElement | null) => void, boolean] {
  const [el, setEl] = useState<HTMLElement | null>(null);
  const [wide, setWide] = useState(false);
  useEffect(() => {
    if (!el || typeof ResizeObserver === "undefined") return;
    const observer = new ResizeObserver(([entry]) => {
      if (entry) setWide(entry.contentRect.width >= min);
    });
    observer.observe(el);
    return () => observer.disconnect();
  }, [el, min]);
  return [useCallback((node: HTMLElement | null) => setEl(node), []), wide];
}
