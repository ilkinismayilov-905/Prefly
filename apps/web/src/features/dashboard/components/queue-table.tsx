"use client";

import type { Schemas } from "@payproof/api-client";
import { packagesText, queueText as t } from "@payproof/api-client/i18n";
import { ArrowDown, ArrowUp, ArrowUpDown } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import type { MouseEvent, ReactNode } from "react";
import { Money } from "@/components/format";
import { PackageStatusBadge } from "@/components/status/status-badges";
import type { Sort } from "@/components/ui/data-table";
import { cn } from "@/lib/utils";
import { Age, Discrepancy, problemDays } from "./queue-cells";
import { QueueList } from "./queue-list";

type Item = Schemas["PackageListItem"];
type SortKey =
  "invoice_number" | "customer" | "status" | "blocking" | "total" | "problem_age" | "owner";

function Header({
  id,
  label,
  sort,
  onSort,
  className,
}: {
  id?: SortKey;
  label: string;
  sort: Sort;
  onSort: (sort: Sort) => void;
  className?: string;
}) {
  const sorted = id && sort.id === id ? (sort.desc ? "desc" : "asc") : null;
  const Icon = sorted === "asc" ? ArrowUp : sorted === "desc" ? ArrowDown : ArrowUpDown;
  return (
    <th
      scope="col"
      aria-sort={
        id
          ? sorted === "asc"
            ? "ascending"
            : sorted === "desc"
              ? "descending"
              : "none"
          : undefined
      }
      className={cn(
        "text-text-3 h-8 px-3 text-left text-xs font-medium whitespace-nowrap",
        className,
      )}
    >
      {id ? (
        <button
          type="button"
          onClick={() => onSort({ id, desc: sorted === "asc" })}
          className="hover:text-text focus-visible:ring-ring -mx-1 inline-flex items-center gap-1 rounded-sm px-1 outline-none focus-visible:ring-2 pointer-coarse:min-h-11"
        >
          {label}
          <Icon aria-hidden className={cn("size-3", sorted ? "text-brand" : "opacity-40")} />
        </button>
      ) : (
        label
      )}
    </th>
  );
}

const Cell = ({ className, children }: { className?: string; children: ReactNode }) => (
  <td className={cn("h-11 px-3 align-middle", className)}>{children}</td>
);

/**
 * Compact review queue. Narrow containers keep invoice, status/discrepancy and age; customer,
 * amount and owner move under the invoice. The invoice link is the keyboard path; a row click
 * is the mouse shortcut to the same page.
 */
export function QueueTable({
  items,
  asOf,
  caption,
  sort,
  onSort,
  empty,
}: {
  items: Item[];
  /** The dashboard's clock: problem age is counted to it, not to the browser's. */
  asOf: string | undefined;
  caption: string;
  sort: Sort;
  onSort: (sort: Sort) => void;
  empty: ReactNode;
}) {
  const router = useRouter();
  const c = t.columns;
  const head = { sort, onSort };
  const open = (event: MouseEvent, p: Item) => {
    const own = (event.target as Element).closest("a, button");
    const modified = event.metaKey || event.ctrlKey || event.shiftKey || event.button !== 0;
    if (!own && !modified && !window.getSelection()?.toString()) router.push(`/packages/${p.id}`);
  };
  if (items.length === 0) return empty;
  return (
    <div className="@container">
      <QueueList items={items} asOf={asOf} caption={caption} />
      <div className="relative hidden overflow-x-auto @xl:block">
        <table className="w-full border-collapse text-sm">
          <caption className="sr-only">{caption}</caption>
          <thead className="border-border border-b">
            <tr>
              <Header id="invoice_number" label={c.invoice} {...head} />
              <Header
                id="customer"
                label={c.customer}
                {...head}
                className="hidden @3xl:table-cell"
              />
              <Header id="status" label={c.status} {...head} />
              <Header
                id="blocking"
                label={c.discrepancy}
                {...head}
                className="hidden @2xl:table-cell"
              />
              <Header
                id="total"
                label={c.amount}
                {...head}
                className="hidden text-right @3xl:table-cell"
              />
              <Header id="problem_age" label={c.waiting} {...head} className="text-right" />
              <Header id="owner" label={c.owner} {...head} className="hidden @5xl:table-cell" />
            </tr>
          </thead>
          <tbody>
            {items.map((p) => {
              return (
                <tr
                  key={p.id}
                  onClick={(e) => open(e, p)}
                  className="border-border hover:bg-surface-2 cursor-pointer border-b last:border-b-0"
                >
                  <Cell>
                    <Link
                      href={`/packages/${p.id}`}
                      className="focus-visible:ring-ring rounded-sm font-medium tabular-nums outline-none hover:underline focus-visible:ring-2 pointer-coarse:inline-flex pointer-coarse:min-h-11 pointer-coarse:items-center"
                    >
                      {p.invoice_number ?? packagesText.columns.processing}
                    </Link>
                    <div className="text-text-3 text-xs tabular-nums">
                      <span className="@3xl:hidden">{`${p.customer.name} · `}</span>
                      {`v${p.version}`}
                      {p.po_ref && ` · ${p.po_ref}`}
                    </div>
                  </Cell>
                  <Cell className="hidden max-w-56 truncate @3xl:table-cell">
                    {p.customer.name}
                  </Cell>
                  <Cell>
                    <PackageStatusBadge status={p.status} />
                    {/* narrow: the discrepancy column is folded under the status */}
                    {p.blocking.length > 0 && (
                      <div className="mt-0.5 max-w-60 text-xs @2xl:hidden">
                        <Discrepancy blocking={p.blocking} />
                      </div>
                    )}
                  </Cell>
                  <Cell className="hidden max-w-80 @2xl:table-cell">
                    <Discrepancy blocking={p.blocking} />
                  </Cell>
                  <Cell className="hidden text-right @3xl:table-cell">
                    {p.total ? (
                      <Money {...p.total} />
                    ) : (
                      <span className="text-text-3">{t.notExtracted}</span>
                    )}
                  </Cell>
                  <Cell className="text-right tabular-nums whitespace-nowrap">
                    <Age days={problemDays(p, asOf)} />
                  </Cell>
                  <Cell className="text-text-2 hidden whitespace-nowrap @5xl:table-cell">
                    {p.owner.full_name}
                  </Cell>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}
