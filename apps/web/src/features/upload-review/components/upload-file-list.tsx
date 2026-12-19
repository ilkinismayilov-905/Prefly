"use client";

import { CircleCheck, CircleX, ShieldAlert, X, type LucideIcon } from "lucide-react";
import type { ReactNode } from "react";
import { StatusBadge } from "@/components/status/status-badges";
import { Button } from "@/components/ui/button";
import { isUsable, type IntakeFile } from "../intake-api";
import { selectText as t } from "../texts-select";

const badge = {
  CLEAN: { tone: "success", icon: CircleCheck },
  QUARANTINED: { tone: "danger", icon: ShieldAlert },
  REJECTED: { tone: "danger", icon: CircleX },
  PENDING_SCAN: { tone: "neutral", icon: CircleCheck },
} as const satisfies Record<IntakeFile["status"], { tone: string; icon: LucideIcon }>;

const kb = (bytes: number) => `${Math.max(1, Math.round(bytes / 1024))} KB`;

/** Files of a session. A file that is not CLEAN is flagged with its reason and gets no extras. */
export function UploadFileList({
  files,
  onRemove,
  extra,
}: {
  files: IntakeFile[];
  onRemove?: (file: IntakeFile) => void;
  /** Rendered under a usable (CLEAN) file only — kind, preview, grouping. */
  extra?: (file: IntakeFile) => ReactNode;
}) {
  if (files.length === 0) return <p className="text-text-2 text-sm">{t.empty}</p>;
  return (
    <ul aria-label={t.listTitle} className="flex flex-col gap-2">
      {files.map((f) => (
        <li
          key={f.id}
          data-status={f.status}
          className="bg-surface border-border rounded-md border p-3 data-[status=QUARANTINED]:border-danger data-[status=REJECTED]:border-danger/60"
        >
          <div className="flex flex-wrap items-center gap-2">
            <span className="min-w-0 flex-1 truncate text-sm font-semibold">{f.file_name}</span>
            <span className="text-text-3 text-xs">{kb(f.size_bytes)}</span>
            <StatusBadge {...badge[f.status]} label={t.status[f.status]} />
            {onRemove && (
              <Button
                type="button"
                variant="ghost"
                size="icon-sm"
                aria-label={t.remove(f.file_name)}
                onClick={() => onRemove(f)}
              >
                <X aria-hidden />
              </Button>
            )}
          </div>
          {isUsable(f) ? (
            extra?.(f)
          ) : (
            <p className="text-danger mt-1 text-xs">
              {f.reason && `${t.reason[f.reason]} `}
              {t.notUsable}
            </p>
          )}
        </li>
      ))}
    </ul>
  );
}
