import { customersText as t } from "@payproof/api-client/i18n";
import type { ReactNode } from "react";
import { useRuleImpact } from "../queries";
import type { RuleChange } from "../rules";
import { RuleChanges } from "./rule-changes";

/** What the new version changes and which packages it touches (counts from the package list). */
export function SaveSummary({
  customerId,
  changes,
  children,
}: {
  customerId: string;
  changes: RuleChange[];
  children: ReactNode;
}) {
  const impact = useRuleImpact(customerId);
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
        {impact.isError ? (
          <p className="text-text-3 text-xs">{t.impactUnknown}</p>
        ) : impact.recheck === undefined || impact.approvals === undefined ? (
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
      {children}
    </div>
  );
}
