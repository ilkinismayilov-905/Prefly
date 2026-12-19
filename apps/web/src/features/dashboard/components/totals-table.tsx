import type { Schemas } from "@payproof/api-client";
import { Money } from "@/components/format";
import { approverText as t } from "../texts-approver";

const th = "text-text-2 px-3 py-1.5 text-left text-xs font-medium";
const td = "px-3 py-1.5";

/** One row per currency, as the server computed it: AZN and USD are never added together. */
export function TotalsTable({
  caption,
  rows,
}: {
  caption: string;
  rows: Schemas["CurrencyTotal"][];
}) {
  return (
    <table className="w-full text-sm">
      <caption className="sr-only">{caption}</caption>
      <thead>
        <tr>
          <th scope="col" className={th}>
            {t.currency}
          </th>
          <th scope="col" className={`${th} text-right`}>
            {t.packages}
          </th>
          <th scope="col" className={`${th} text-right`}>
            {t.amount}
          </th>
        </tr>
      </thead>
      <tbody>
        {rows.map((r) => (
          <tr key={r.total.currency} className="border-border border-t">
            <th scope="row" className={`${td} text-left font-medium`}>
              {r.total.currency}
            </th>
            <td className={`${td} text-right tabular-nums`}>{r.package_count}</td>
            <td className={`${td} text-right`}>
              <Money {...r.total} />
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
