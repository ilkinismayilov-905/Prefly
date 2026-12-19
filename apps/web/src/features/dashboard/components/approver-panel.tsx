import type { Schemas } from "@payproof/api-client";
import Link from "next/link";
import { Panel } from "@/components/ui/layout";
import { registryHref } from "../drilldown";
import type { DashFilters } from "../filters";
import { approverText as t } from "../texts-approver";
import { TotalsTable } from "./totals-table";

/** Approver view: what waits for a decision (per currency) and how long processing takes. */
export function ApproverPanel({
  readyCount,
  readyAmounts,
  processing,
  filters,
}: {
  filters?: DashFilters;
  readyCount: number;
  readyAmounts: Schemas["CurrencyTotal"][];
  /** `undefined`: metrics not loaded; `null`: no package has a first approval yet. */
  processing?: Schemas["DurationStat"] | null;
}) {
  const href = registryHref(filters ?? {}, { status: ["READY_FOR_APPROVAL"] });
  return (
    <div className="grid gap-3 @3xl:grid-cols-2">
      <Panel title={t.queueTitle}>
        {readyAmounts.length === 0 ? (
          <p className="text-text-2 text-sm">{t.queueEmpty}</p>
        ) : (
          <TotalsTable caption={t.totalsCaption} rows={readyAmounts} />
        )}
        <Link
          href={href}
          className="text-brand mt-2 inline-block text-sm hover:underline pointer-coarse:inline-flex pointer-coarse:min-h-11 pointer-coarse:items-center"
        >
          {t.queueLink(readyCount)}
        </Link>
      </Panel>
      <Panel title={t.timeTitle}>
        {processing === undefined ? (
          <p className="text-text-2 text-sm">{t.noMetrics}</p>
        ) : processing ? (
          <>
            <p className="text-lg font-semibold tabular-nums">
              {t.timeValue(processing.average_hours)}
            </p>
            <p className="text-text-2 text-xs">{t.timeSample(processing.sample_count)}</p>
          </>
        ) : (
          <p className="text-text-2 text-sm">{t.timeNone}</p>
        )}
      </Panel>
    </div>
  );
}
