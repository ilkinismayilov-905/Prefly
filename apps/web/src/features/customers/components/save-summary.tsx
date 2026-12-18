import { customersText as t } from "@payproof/api-client/i18n";
import type { ReactNode } from "react";
import type { RuleChange } from "../rules";
import { RuleChanges } from "./rule-changes";

/** What the new version changes and what it touches: counts come from the server preview. */
export function SaveSummary({
  changes,
  impact,
  failed,
  ack,
  onAck,
  ackError,
  children,
}: {
  changes: RuleChange[];
  /** null while the preview is loading or failed. */
  impact: { recheck: number; approvals: number } | null;
  failed: boolean;
  ack: boolean;
  onAck: (v: boolean) => void;
  ackError: string | null;
  children: ReactNode;
}) {
  const needsAck = changes.length > 0 && (!impact || impact.recheck > 0 || impact.approvals > 0);
  return (
    <div className="border-border flex flex-col gap-3 border-t pt-3">
      <div aria-live="polite">
        <h3 className="text-text-2 mb-1 text-xs font-semibold">{t.changesTitle}</h3>
        {changes.length ? (
          <RuleChanges changes={changes} />
        ) : (
          <p className="text-text-3 text-xs">{t.noChanges}</p>
        )}
      </div>
      <div>
        <h3 className="text-text-2 mb-1 text-xs font-semibold">{t.impactTitle}</h3>
        {failed ? (
          <p className="text-text-3 text-xs">{t.impactUnknown}</p>
        ) : !impact ? (
          <p className="bg-surface-3 h-8 animate-pulse rounded-sm" aria-hidden />
        ) : (
          <ul className="text-text-2 flex list-disc flex-col gap-0.5 pl-4 text-xs">
            <li>{impact.recheck ? t.impactRecheck(impact.recheck) : t.impactNone}</li>
            {impact.approvals > 0 && (
              <li className="text-text font-medium">{t.impactApprovals(impact.approvals)}</li>
            )}
            <li>{t.impactExported}</li>
          </ul>
        )}
      </div>
      {needsAck && (failed || impact) && (
        <div className="flex flex-col gap-1">
          <label className="flex items-start gap-2 text-xs">
            <input
              type="checkbox"
              checked={ack}
              onChange={(e) => onAck(e.target.checked)}
              aria-invalid={Boolean(ackError) || undefined}
              aria-describedby={ackError ? "impact-ack-err" : undefined}
              className="mt-0.5"
            />
            {failed || !impact ? t.impactAckUnknown : t.impactAck(impact.recheck, impact.approvals)}
          </label>
          {ackError && (
            <p id="impact-ack-err" className="text-danger text-xs">
              {ackError}
            </p>
          )}
        </div>
      )}
      {children}
    </div>
  );
}
