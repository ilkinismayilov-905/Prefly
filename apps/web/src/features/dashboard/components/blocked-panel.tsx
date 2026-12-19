import type { Schemas } from "@payproof/api-client";
import Link from "next/link";
import { Money } from "@/components/format";
import { Panel } from "@/components/ui/layout";
import { BLOCKED_STATUSES, registryHref } from "../drilldown";
import type { DashFilters } from "../filters";
import { blockedText as t } from "../texts-blocked";
import { TotalsTable } from "./totals-table";

/**
 * Blocked packages: full invoice value (not a loss) apart from the evidence-backed mismatch. The
 * count opens the registry with the dashboard's filters; the formula and any data gap are stated.
 */
export function BlockedPanel({
  blocked,
  filters = {},
}: {
  blocked: Schemas["DashboardMetrics"]["blocked"];
  filters?: DashFilters;
}) {
  return (
    <Panel title={t.title}>
      {blocked.package_count === 0 ? (
        <p className="text-text-2 text-sm">{t.empty}</p>
      ) : (
        <div className="flex flex-col gap-2">
          <p className="text-sm">
            <Link
              href={registryHref(filters, { status: BLOCKED_STATUSES })}
              className="text-brand hover:underline pointer-coarse:inline-flex pointer-coarse:min-h-11 pointer-coarse:items-center"
            >
              {t.countLink(blocked.package_count)}
            </Link>
          </p>
          <TotalsTable caption={t.caption} rows={blocked.invoice_value} />
          <h3 className="text-sm font-medium">{t.mismatch}</h3>
          {blocked.measurable_mismatch.length === 0 ? (
            <p className="text-text-2 text-sm">{blocked.data_gap ? t.notMeasured : t.noMismatch}</p>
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
          <div className="text-text-3 text-xs">
            <h3 className="font-medium">{t.formulaTitle}</h3>
            <ul className="list-disc pl-4">
              <li>{t.formulaValue}</li>
              <li>{t.formulaMismatch}</li>
              <li>{t.formulaCurrency}</li>
            </ul>
          </div>
        </div>
      )}
    </Panel>
  );
}
