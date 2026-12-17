"use client";

import { usePathname, useSearchParams } from "next/navigation";
import { useEffect, useRef } from "react";

const KEY = "prefly.scroll";
const read = (): Record<string, number> => {
  try {
    return JSON.parse(sessionStorage.getItem(KEY) ?? "{}") as Record<string, number>;
  } catch {
    return {};
  }
};

export const saveScroll = (url: string, top: number) =>
  sessionStorage.setItem(KEY, JSON.stringify({ ...read(), [url]: Math.round(top) }));
export const savedScroll = (url: string): number => read()[url] ?? 0;

/**
 * The app scrolls inside `#content`, so the browser cannot restore it. Remember each URL's offset
 * and put it back when the user comes back with Back/Forward (a fresh link starts at the top).
 */
export function useScrollRestore() {
  const url = `${usePathname()}?${useSearchParams().toString()}`;

  useEffect(() => {
    const el = document.getElementById("content");
    if (!el) return;
    let frame = 0;
    const onScroll = () => {
      cancelAnimationFrame(frame);
      frame = requestAnimationFrame(() => saveScroll(url, el.scrollTop));
    };
    el.addEventListener("scroll", onScroll, { passive: true });
    return () => {
      cancelAnimationFrame(frame);
      el.removeEventListener("scroll", onScroll);
    };
  }, [url]);

  // popstate fires before the new route renders: the flag is already set when `url` changes
  const traversal = useRef(false);
  useEffect(() => {
    const onPop = () => (traversal.current = true);
    window.addEventListener("popstate", onPop);
    return () => window.removeEventListener("popstate", onPop);
  }, []);

  useEffect(() => {
    const fromHistory = traversal.current;
    traversal.current = false;
    const el = document.getElementById("content");
    const top = savedScroll(url);
    if (!el || !fromHistory || top === 0) return;
    let tries = 0;
    let timer = 0;
    const restore = () => {
      el.scrollTop = top;
      // the list may still be loading and too short: try again for a moment
      if (Math.abs(el.scrollTop - top) > 2 && ++tries < 20) timer = window.setTimeout(restore, 100);
    };
    restore();
    return () => window.clearTimeout(timer);
  }, [url]);
}

/** Mount once inside the app shell; renders nothing. Needs a Suspense boundary (search params). */
export function ScrollRestore() {
  useScrollRestore();
  return null;
}
