import type { Schemas } from "@payproof/api-client";
import { formatMoney } from "@payproof/api-client/format";
import { reportText as t } from "../report-texts";

/** One card per currency; the server sums each currency over the whole filter, never across them. */
export function ReportTotals({ totals }: { totals: Schemas["ReceivableTotal"][] }) {
  if (totals.length === 0) return null;
  return (
    <section
      aria-label={t.totalsLabel}
      className="grid grid-cols-[repeat(auto-fit,minmax(16rem,1fr))] gap-2"
    >
      {totals.map((c) => (
        <dl key={c.currency} className="bg-surface border-border rounded-md border p-3 text-sm">
          <dt className="font-semibold">
            {c.currency} <span className="text-text-3 font-normal">· {t.totalCount(c.count)}</span>
          </dt>
          {(
            [
              [t.amount, c.amount],
              [t.balance, c.balance],
              [t.overdue, c.overdue_balance],
            ] as const
          ).map(([label, money]) => (
            <div key={label} className="flex justify-between gap-3 pt-1">
              <dd className="text-text-2 order-1">{label}</dd>
              <dd className="order-2 tabular-nums">{formatMoney(money)}</dd>
            </div>
          ))}
        </dl>
      ))}
    </section>
  );
}
