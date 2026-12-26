"use client";

import { useState } from "react";
import { useMe } from "@/features/auth";
import { useReminderPreview } from "./queries";

/** Overdue reminder draft for a manager: text only, nothing is sent from here. */
export function ReminderPreview({
  packageId,
  overdueDays,
}: {
  packageId: string;
  overdueDays: number | undefined;
}) {
  const allowed = useMe().data?.permissions?.includes("MANAGE_RECEIVABLES") ?? false;
  const [open, setOpen] = useState(false);
  const preview = useReminderPreview(packageId, open && allowed);
  if (!allowed || !overdueDays || overdueDays <= 0) return null;

  return (
    <section
      aria-label="Xatırlatma önizləməsi"
      className="border-border space-y-2 rounded-md border p-4 text-sm"
    >
      <button
        type="button"
        onClick={() => setOpen(true)}
        className="border-border rounded-md border px-3 py-2 font-medium pointer-coarse:min-h-11"
      >
        Xatırlatma önizləməsi
      </button>
      {open && preview.isError && (
        <div role="alert" className="text-danger">
          {preview.error instanceof Error ? preview.error.message : "Önizləmə hazırlanmadı"}
        </div>
      )}
      {open && preview.data && (
        <div className="bg-surface-2 space-y-2 rounded-md p-3">
          <p className="font-medium">{preview.data.subject}</p>
          <p className="whitespace-pre-line">{preview.data.body}</p>
          <p className="text-text-3">
            Göndərilmir: bu yalnız qaralamadır, xarici göndəriş söndürülüb.
          </p>
        </div>
      )}
    </section>
  );
}
