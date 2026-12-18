"use client";

import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useState } from "react";

/** The router context is absent in isolated component tests. */
function useOptionalRouter() {
  try {
    return useRouter(); // only reads a context, then throws without one
  } catch {
    return null;
  }
}

/**
 * "Only fields that need review": lives in the URL (`?review=1`) so it can be shared and Back works.
 * The checkbox follows a local copy that the URL keeps in sync, so it reacts at once.
 */
export function useReviewFilter(): [boolean, (on: boolean) => void] {
  const router = useOptionalRouter();
  const params = useSearchParams();
  const pathname = usePathname();
  const inUrl = params?.get("review") === "1";
  const [on, setOn] = useState(inUrl);
  const [seen, setSeen] = useState(inUrl);
  if (seen !== inUrl) {
    // the URL changed (Back, a shared link): follow it
    setSeen(inUrl);
    setOn(inUrl);
  }
  const set = (next: boolean) => {
    setOn(next);
    const sp = new URLSearchParams(params?.toString() ?? "");
    if (next) sp.set("review", "1");
    else sp.delete("review");
    const qs = sp.toString();
    router?.replace(`${pathname ?? ""}${qs ? `?${qs}` : ""}`, { scroll: false });
  };
  return [on, set];
}
