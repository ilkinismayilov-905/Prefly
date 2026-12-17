"use client";

import { connectionText } from "@payproof/api-client/i18n";
import { useQueryClient } from "@tanstack/react-query";
import { RefreshCw, WifiOff } from "lucide-react";
import { useEffect, useRef } from "react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Banner } from "@/components/ui/layout";
import { useLiveStatus } from "./live";

/** Shown while the live stream is down; "refresh now" refetches what is on screen at once. */
export function LiveStatusBanner() {
  const status = useLiveStatus();
  const client = useQueryClient();
  const wasDown = useRef(false);
  useEffect(() => {
    if (status === "reconnecting") wasDown.current = true;
    else if (status === "live" && wasDown.current) {
      wasDown.current = false;
      toast.success(connectionText.restored, { id: "live-restored" });
    }
  }, [status]);
  if (status !== "reconnecting") return null;
  return (
    <Banner
      tone="warning"
      role="status"
      icon={WifiOff}
      title={connectionText.lostTitle}
      className="mb-4"
      actions={
        <Button variant="outline" onClick={() => void client.refetchQueries({ type: "active" })}>
          <RefreshCw aria-hidden />
          {connectionText.refreshNow}
        </Button>
      }
    >
      {connectionText.lostBody}
    </Banner>
  );
}
