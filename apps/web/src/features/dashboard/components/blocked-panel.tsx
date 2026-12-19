import type { Schemas } from "@payproof/api-client";
import { Money } from "@/components/format";
import { Panel } from "@/components/ui/layout";
import { blockedText as t } from "../texts-blocked";
import { TotalsTable } from "./totals-table";

/** Blocked packages: full invoice value (not a loss) apart from the evidence-backed mismatch. */
export function BlockedPanel({ blocked }: { blocked: Schemas["DashboardMetrics"]["blocked"] }) {
  return (
    <Panel title={t.title}>
      {blocked.package_count === 0 ? (
        <p className="text-text-2 text-sm">{t.empty}</p>
      ) : (
        <div className="flex flex-col gap-2">
          <p className="text-sm">{t.count(blocked.package_count)}</p>
          <TotalsTable caption={t.caption} rows={blocked.invoice_value} />
          <h3 className="text-sm font-medium">{t.mismatch}</h3>
          {blocked.measurable_mismatch.length === 0 ? (
            <p className="text-text-2 text-sm">{t.noMismatch}</p>
          ) : (
            <ul className="text-sm">
              {blocked.measurable_mismatch.map((m) => (
                <li key={m.amount.currency}>
                  <Money {...m.amount} /> · {t.count(m.package_count)}
                </li>
              ))}
            </ul>
          )}
          {blocked.data_gap && (
            <p role="note" className="text-warning text-sm">
              {t.dataGap(blocked.unmeasured_package_count)}
            </p>
          )}
          <p className="text-text-3 text-xs">{t.note}</p>
        </div>
      )}
    </Panel>
  );
}
