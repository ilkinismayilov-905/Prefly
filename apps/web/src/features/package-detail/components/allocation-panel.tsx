import type { Schemas } from "@payproof/api-client";
import { formatQuantity } from "@payproof/api-client/format";
import { allocationText as t } from "@payproof/api-client/i18n";
import { CircleX, Info, TriangleAlert } from "lucide-react";
import { Panel } from "@/components/ui/layout";
import { cn } from "@/lib/utils";
import { exceedsReceived, isOverAllocated } from "../allocation";
import { deliveryRefs } from "../document-ref";
import { useAllocations } from "../queries";

type Line = Schemas["AllocationLine"];

const NUM = "px-2 py-1.5 text-right tabular-nums";
// formatQuantity takes unsigned strings: the sign of a negative remainder is kept here
const qty = (q: string, unit: string | null) => {
  const neg = q.startsWith("-");
  const text = formatQuantity(neg ? q.slice(1) : q);
  return `${neg ? "−" : ""}${text}${unit ? ` ${unit}` : ""}`;
};

function Row({ line }: { line: Line }) {
  const over = isOverAllocated(line);
  return (
    <tr className={cn("border-border border-t", over && "bg-danger-bg")}>
      <th scope="row" className="px-2 py-1.5 text-left font-semibold">
        {line.po_number}
      </th>
      <td className="px-2 py-1.5">{line.product_code}</td>
      <td className={NUM}>{qty(line.ordered, line.unit)}</td>
      <td className={NUM}>{qty(line.received, line.unit)}</td>
      <td className={NUM}>{qty(line.previously_invoiced, line.unit)}</td>
      <td className={NUM}>{qty(line.currently_allocated, line.unit)}</td>
      <td className={cn(NUM, over && "text-danger font-semibold")}>
        {over && <CircleX aria-hidden className="mr-1 inline size-3.5" />}
        {qty(line.remaining, line.unit)}
        {over && <span className="sr-only">{`: ${t.over}`}</span>}
      </td>
    </tr>
  );
}

/** Read-only split: the contract has no allocation edit endpoint (it follows documents and links). */
export function AllocationPanel({ pkg }: { pkg: Schemas["PackageDetail"] }) {
  const q = useAllocations(pkg.id);
  const lines = q.data?.lines ?? [];
  const c = t.columns;
  const contradictory = lines.filter(exceedsReceived);
  const notes = deliveryRefs(pkg);
  return (
    <Panel title={t.title}>
      {contradictory.length > 0 && (
        <div
          role="alert"
          className="bg-warning-bg text-warning mb-2 flex gap-1.5 rounded-md p-2 text-sm"
        >
          <TriangleAlert aria-hidden className="mt-px size-4 shrink-0" />
          <div>
            <b>{t.contradictory}</b>
            <ul>
              {contradictory.map((l) => (
                <li key={l.order_line_id}>{t.contradictoryLine(l.po_number, l.product_code)}</li>
              ))}
            </ul>
            {notes.length > 0 && <p>{t.againstNotes(notes.join(", "))}</p>}
          </div>
        </div>
      )}
      {q.isError ? (
        <p role="alert" className="text-danger text-sm">
          {t.error}
        </p>
      ) : q.isPending ? null : lines.length === 0 ? (
        <p className="text-text-2 text-sm">{t.empty}</p>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <caption className="sr-only">{t.caption}</caption>
            <thead>
              <tr className="text-text-3 text-xs">
                {[c.po, c.product].map((h) => (
                  <th key={h} scope="col" className="px-2 py-1 text-left">
                    {h}
                  </th>
                ))}
                {[c.ordered, c.received, c.previouslyInvoiced, c.allocated, c.remaining].map(
                  (h) => (
                    <th key={h} scope="col" className="px-2 py-1 text-right">
                      {h}
                    </th>
                  ),
                )}
              </tr>
            </thead>
            <tbody>
              {lines.map((l) => (
                <Row key={l.order_line_id} line={l} />
              ))}
            </tbody>
          </table>
        </div>
      )}
      <p className="text-text-3 mt-2 flex gap-1.5 text-xs">
        <Info aria-hidden className="size-4 shrink-0" />
        {t.readOnly}
      </p>
    </Panel>
  );
}
