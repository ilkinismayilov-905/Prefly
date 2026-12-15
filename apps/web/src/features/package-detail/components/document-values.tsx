import type { Schemas } from "@payproof/api-client";
import { detailText, reviewText as t } from "@payproof/api-client/i18n";
import { Eye } from "lucide-react";
import { cn } from "@/lib/utils";
import { COLUMNS, display, lineCode, STATE } from "./comparison-panel";
import type { SourceSelection } from "./evidence-pane";

/**
 * The disputed field as every document states it, side by side — the server's comparison cells,
 * with their own state and source. An empty cell says "—", an unread one says so; never a guess.
 */
export function DocumentValues({
  rows,
  rule,
  confirmedOrder,
  onSource,
}: {
  rows: Schemas["ComparisonRow"][];
  rule: string;
  /** The order column is a suggestion until a person confirms the link. */
  confirmedOrder: boolean;
  onSource: (selection: SourceSelection) => void;
}) {
  const cols = detailText.comparisonColumns;
  return (
    <div className="border-border overflow-x-auto rounded-md border">
      <table className="w-full border-collapse text-xs">
        <caption className="sr-only">{t.valuesCaption(rule)}</caption>
        <thead className="bg-surface-2 text-text-3">
          <tr>
            <th scope="col" className="px-2 py-1.5 text-left font-medium">
              {cols.field}
            </th>
            {COLUMNS.map((c) => (
              <th key={c} scope="col" className="px-2 py-1.5 text-left font-medium">
                {c === "order" && !confirmedOrder ? detailText.unconfirmed(cols[c]) : cols[c]}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => {
            const name = row.group ? `${lineCode(row.key)} ${row.label}` : row.label;
            return (
              <tr key={row.key} className="border-border border-t">
                <th scope="row" className="px-2 py-1.5 text-left font-normal">
                  {name}
                </th>
                {COLUMNS.map((c) => {
                  const cell = row[c];
                  const state =
                    cell.state === "mismatch" || cell.state === "unknown"
                      ? STATE[cell.state]
                      : null;
                  return (
                    <td key={c} className={cn("px-2 py-1.5 tabular-nums", state?.cls)}>
                      <span className="inline-flex items-center gap-1">
                        {state && <state.Icon aria-hidden className="size-3.5 shrink-0" />}
                        {display(row, cell)}
                        {state && <span className="sr-only">{` — ${detailText[state.sr]}`}</span>}
                        {cell.evidence && (
                          <button
                            type="button"
                            aria-label={detailText.viewSourceOf(name, cols[c])}
                            title={detailText.viewSource}
                            onClick={() => onSource({ evidence: cell.evidence!, label: name })}
                            className="text-text-3 hover:text-text hover:bg-surface-3 focus-visible:ring-ring inline-grid size-6 place-items-center rounded-sm outline-none focus-visible:ring-2 pointer-coarse:size-11"
                          >
                            <Eye aria-hidden className="size-3.5" />
                          </button>
                        )}
                      </span>
                    </td>
                  );
                })}
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
