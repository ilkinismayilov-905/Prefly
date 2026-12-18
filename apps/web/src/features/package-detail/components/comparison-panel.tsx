import type { Schemas } from "@payproof/api-client";
import { formatMoney, formatQuantity } from "@payproof/api-client/format";
import { detailText as t, fieldReviewText as f } from "@payproof/api-client/i18n";
import { CircleHelp, CircleX, Eye, Info, Pencil } from "lucide-react";
import { Fragment, useId } from "react";
import { Panel } from "@/components/ui/layout";
import { cn } from "@/lib/utils";
import { useReviewFilter } from "../review-filter";
import { FieldMarker } from "./field-meta";

type Pkg = Schemas["PackageDetail"];
type Row = Schemas["ComparisonRow"];
type Cell = Schemas["ComparisonCell"];
type Column = "invoice" | "order" | "delivery";

/** "lines[KY-10].unit_price" → "KY-10" (the row key, not the display text). */
export const lineCode = (key: string) => /^lines\[(.+?)\]/.exec(key)?.[1] ?? "";

export const COLUMNS: Column[] = ["invoice", "order", "delivery"];

/** Decimal strings stay strings: money and quantities go through the shared formatters. */
export function display(row: Row, cell: Cell) {
  if (cell.value === null) return cell.state === "unknown" ? t.notRead : "—";
  if (row.key.endsWith(".qty")) return formatQuantity(cell.value);
  if (cell.currency) return formatMoney(cell.value, cell.currency);
  return cell.value;
}

// colour is never the only signal: icon + words (sr-only) go with it
export const STATE = {
  mismatch: { cls: "bg-danger-bg text-danger font-semibold", Icon: CircleX, sr: "mismatchSr" },
  unknown: { cls: "bg-warning-bg text-warning font-semibold", Icon: CircleHelp, sr: "unknownSr" },
} as const;

interface Props {
  pkg: Pkg;
  /** Opens the evidence viewer for a cell's source. */
  onEvidence: (evidence: Schemas["Evidence"], label: string) => void;
  /** Opens the correction dialog for an extracted field; absent when the role may not edit. */
  onCorrect?: (fieldId: string) => void;
}

/** Invoice · order · delivery side by side (prototype `comparePanel`). */
export function ComparisonPanel({ pkg, onEvidence, onCorrect }: Props) {
  const caption = t.comparisonCaption;
  const uid = useId();
  const [onlyReview, setOnlyReview] = useReviewFilter();
  // only extracted fields are correctable (order values come from the order system)
  const extracted = new Map(pkg.fields.map((f) => [f.id, f]));
  const needReview = new Set(
    pkg.fields.filter((f) => f.review_status === "REVIEW_REQUIRED").map((f) => f.id),
  );
  const rows = onlyReview
    ? pkg.comparison.rows.filter((r) => r.invoice.field_id && needReview.has(r.invoice.field_id))
    : pkg.comparison.rows;
  const iconBtn =
    "text-text-3 hover:text-text hover:bg-surface-2 focus-visible:ring-ring inline-grid size-7 place-items-center rounded-sm outline-none focus-visible:ring-2 pointer-coarse:size-11";
  return (
    <Panel
      title={t.comparison}
      flush
      actions={
        <span className="flex items-center gap-3">
          <label className="text-text-2 flex items-center gap-1.5 text-xs">
            <input
              type="checkbox"
              checked={onlyReview}
              onChange={(e) => setOnlyReview(e.target.checked)}
              className="focus-visible:ring-ring size-4 outline-none focus-visible:ring-2"
            />
            {f.filter}
          </label>
          <span className="text-text-3 text-xs">{t.aiSourced}</span>
        </span>
      }
    >
      <div className="overflow-x-auto">
        <table className="w-full border-collapse text-sm">
          <caption className="sr-only">{caption}</caption>
          <thead>
            <tr className="bg-surface-2 text-text-3 text-left text-xs font-medium">
              <th scope="col" className="px-3 py-1.5">
                {t.comparisonColumns.field}
              </th>
              {COLUMNS.map((key) => (
                <th key={key} scope="col" className="px-3 py-1.5">
                  {key === "order" && !pkg.link.confirmed
                    ? t.unconfirmed(t.comparisonColumns[key])
                    : t.comparisonColumns[key]}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((row, i) => (
              <Fragment key={row.key}>
                {row.group && row.group !== rows[i - 1]?.group && (
                  <tr>
                    <th
                      scope="rowgroup"
                      colSpan={4}
                      className="bg-surface-2 text-text-2 px-3 py-1 text-left text-xs font-semibold"
                    >
                      {row.group}
                    </th>
                  </tr>
                )}
                <tr className="border-border border-b last:border-b-0">
                  <th scope="row" className="px-3 py-1.5 text-left font-normal">
                    {row.label}
                  </th>
                  {COLUMNS.map((key) => {
                    const label = t.comparisonColumns[key];
                    const cell = row[key];
                    // the line group makes the name unique (every line has a "Vahid qiymət")
                    const name = row.group ? `${lineCode(row.key)} ${row.label}` : row.label;
                    const state =
                      cell.state === "mismatch" || cell.state === "unknown"
                        ? STATE[cell.state]
                        : null;
                    const field = cell.field_id ? extracted.get(cell.field_id) : undefined;
                    const open = cell.evidence ? () => onEvidence(cell.evidence!, name) : undefined;
                    const hint = `${uid}-${row.key}-${key}`;
                    return (
                      <td
                        key={key}
                        tabIndex={open ? 0 : undefined}
                        aria-describedby={open ? hint : undefined}
                        onClick={open}
                        onKeyDown={(e) => {
                          // only the cell itself: the buttons inside handle their own keys
                          if (
                            open &&
                            e.target === e.currentTarget &&
                            [" ", "Enter"].includes(e.key)
                          ) {
                            e.preventDefault();
                            open();
                          }
                        }}
                        className={cn(
                          "px-3 py-1.5 tabular-nums",
                          open &&
                            "focus-visible:ring-ring cursor-pointer outline-none focus-visible:ring-2 focus-visible:ring-inset",
                          state?.cls,
                        )}
                      >
                        {open && (
                          <span id={hint} hidden>
                            {f.openSource(name, label)}
                          </span>
                        )}
                        <span className="inline-flex flex-wrap items-center gap-1.5">
                          {state && <state.Icon aria-hidden className="size-4 shrink-0" />}
                          {display(row, cell)}
                          {state && <span className="sr-only">{` — ${t[state.sr]}`}</span>}
                          {field && <FieldMarker field={field} />}
                          {cell.evidence && (
                            <button
                              type="button"
                              aria-label={t.viewSourceOf(name, label)}
                              title={t.viewSource}
                              onClick={(e) => {
                                e.stopPropagation(); // the cell's own click would open it twice
                                open!();
                              }}
                              className={iconBtn}
                            >
                              <Eye aria-hidden className="size-4" />
                            </button>
                          )}
                          {onCorrect && field && (
                            <button
                              type="button"
                              aria-label={t.correctOf(name, label)}
                              title={t.correct}
                              onClick={(e) => {
                                e.stopPropagation();
                                onCorrect(cell.field_id!);
                              }}
                              className={iconBtn}
                            >
                              <Pencil aria-hidden className="size-4" />
                            </button>
                          )}
                        </span>
                      </td>
                    );
                  })}
                </tr>
              </Fragment>
            ))}
          </tbody>
        </table>
      </div>
      {onlyReview && rows.length === 0 && (
        <p role="status" className="text-text-2 flex items-center gap-2 px-4 py-3 text-sm">
          <Info aria-hidden className="size-4 shrink-0" />
          {f.empty}
        </p>
      )}
      <p className="bg-surface-2 text-text-2 m-4 flex gap-2 rounded-md p-3 text-sm">
        <Info aria-hidden className="mt-0.5 size-4 shrink-0" />
        <span>
          <b>{t.fixPathsTitle}</b>
          {t.fixPathsBody}
          <b>{t.fixPathsNew}</b>
          {t.fixPathsEnd}
        </span>
      </p>
    </Panel>
  );
}
