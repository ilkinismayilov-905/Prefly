"use client";

import { stateText } from "@payproof/api-client/i18n";
import { WifiOff } from "lucide-react";
import { useSyncExternalStore } from "react";
import { Banner } from "@/components/ui/layout";

const subscribe = (notify: () => void) => {
  window.addEventListener("online", notify);
  window.addEventListener("offline", notify);
  return () => {
    window.removeEventListener("online", notify);
    window.removeEventListener("offline", notify);
  };
};

/** The browser's own connectivity flag; the server snapshot is "online" so SSR never flashes the banner. */
export function useOnline(): boolean {
  return useSyncExternalStore(
    subscribe,
    () => navigator.onLine,
    () => true,
  );
}

/** Shown while the browser reports no network; the live-stream banner covers a dropped stream. */
export function OfflineBanner() {
  if (useOnline()) return null;
  return (
    <Banner
      tone="warning"
      role="status"
      icon={WifiOff}
      title={stateText.offline.title}
      className="mb-4"
    >
      {stateText.offline.body}
    </Banner>
  );
}
