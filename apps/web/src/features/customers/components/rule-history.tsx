"use client";

import { formatDate } from "@payproof/api-client/format";
import { customersText as t } from "@payproof/api-client/i18n";
import { ChevronRight } from "lucide-react";
import { useState } from "react";
import { SkeletonText } from "@/components/ui/skeleton";
import { useRequirementHistory } from "../queries";
import { diffRules } from "../rules";
import { RuleChanges } from "./rule-changes";

/** Immutable rule set versions, newest first, each with what it changed; fetched when opened. */
export function RuleHistory({ customerId, count }: { customerId: string; count: number }) {
  const [open, setOpen] = useState(false);
  const history = useRequirementHistory(customerId, open);
  const items = history.data ?? [];
  return (
    <details className="group" onToggle={(e) => setOpen(e.currentTarget.open)}>
      <summary className="text-text-2 hover:text-text focus-visible:ring-ring flex cursor-pointer list-none items-center gap-1 rounded-sm py-1 text-sm font-medium outline-none focus-visible:ring-2">
        <ChevronRight aria-hidden className="size-4 transition-transform group-open:rotate-90" />
        {t.history(count)}
      </summary>
      {history.isPending && open && <SkeletonText lines={2} />}
      {history.isError && (
        <p role="alert" className="text-danger text-sm">
          {history.error.message}
        </p>
      )}
      <ol className="mt-1">
        {items.map((r, i) => {
          const previous = items[i + 1]; // newest first
          return (
            <li key={r.id} className="border-border flex gap-3 border-t py-2 text-sm">
              <span className="bg-surface-2 border-border h-fit rounded-sm border px-1.5 text-[11px] font-semibold tabular-nums">{`v${r.version}`}</span>
              <div className="flex min-w-0 flex-col gap-1">
                <span className="text-xs">
                  <b className="font-medium tabular-nums">{formatDate(r.effective_from)}</b>
                  <span className="text-text-2">{` · ${r.approved_by.full_name}`}</span>
                </span>
                {previous ? (
                  <RuleChanges changes={diffRules(previous, r)} />
                ) : (
                  <span className="text-text-3 text-xs">{t.firstVersion}</span>
                )}
                <q className="text-text-2 text-xs">{r.reason}</q>
              </div>
            </li>
          );
        })}
      </ol>
    </details>
  );
}
