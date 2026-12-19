"use client";

import type { Schemas } from "@payproof/api-client";
import { useMutation } from "@tanstack/react-query";
import { Ban, Download, RefreshCw } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { ConfirmDialog } from "@/components/ui/confirm-dialog";
import { useCan } from "@/features/auth";
import { saveFile } from "@/lib/download";
import { errorReportCsv, useCancelUnstarted, useRetryFailed } from "../mutations";
import { actionsText as t } from "../texts-actions";

/**
 * Recovery for one batch: retry failed, cancel unstarted (after a confirmation), CSV error report.
 * The server decides what qualifies; here a button only waits for something it could act on.
 * Nothing here approves or exports a package.
 */
export function BatchActions({ batch }: { batch: Schemas["ImportBatchSummary"] }) {
  const allowed = useCan("EDIT_PACKAGE");
  const retry = useRetryFailed(batch.id);
  const cancel = useCancelUnstarted(batch.id);
  const [confirming, setConfirming] = useState(false);
  const csv = useCsvDownload(batch.id);
  if (!allowed) return null;
  const p = batch.progress;
  const problems = p.failed + p.duplicate + p.needs_review + p.cancelled;

  return (
    <div role="group" aria-label={t.label} className="flex flex-wrap gap-2">
      <Button
        variant="outline"
        aria-disabled={retry.isPending || p.failed === 0}
        onClick={() => {
          if (retry.isPending || p.failed === 0) return;
          retry.mutate(undefined, {
            onSuccess: (next) =>
              next.batch.progress.failed < p.failed
                ? toast.success(t.retried)
                : toast.info(t.nothingToRetry),
          });
        }}
      >
        <RefreshCw aria-hidden />
        {t.retry}
      </Button>
      <Button
        variant="outline"
        aria-disabled={cancel.isPending || p.queued === 0}
        onClick={() => p.queued > 0 && setConfirming(true)}
      >
        <Ban aria-hidden />
        {t.cancel}
      </Button>
      <Button
        variant="outline"
        aria-disabled={csv.pending || problems === 0}
        onClick={() => !csv.pending && problems > 0 && csv.run()}
      >
        <Download aria-hidden />
        {t.csv}
      </Button>
      <ConfirmDialog
        open={confirming}
        onOpenChange={setConfirming}
        title={t.cancelTitle}
        description={t.cancelDescription}
        confirmLabel={t.cancelConfirm}
        onConfirm={async () => {
          await cancel.mutateAsync();
          toast.success(t.cancelled);
        }}
      />
    </div>
  );
}

/** Fetches the server CSV and hands it to the browser (BOM: spreadsheets then read UTF-8). */
function useCsvDownload(id: string) {
  const m = useMutation({
    mutationFn: async () => {
      const text = await errorReportCsv(id);
      const blob = new Blob(["﻿", text], { type: "text/csv" });
      await saveFile(`Prefly_idxal_${id.slice(0, 8)}_xetalar.csv`, blob);
      toast.success(t.csvDone);
    },
  });
  return { pending: m.isPending, run: () => m.mutate() };
}
