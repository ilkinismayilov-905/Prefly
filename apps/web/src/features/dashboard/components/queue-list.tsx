import type { Schemas } from "@payproof/api-client";
import { packagesText, queueText as t } from "@payproof/api-client/i18n";
import Link from "next/link";
import { Money } from "@/components/format";
import { PackageStatusBadge } from "@/components/status/status-badges";
import { Age, Discrepancy, problemDays } from "./queue-cells";

/** Phones: one block per package; the whole block opens it (stretched link). */
export function QueueList({
  items,
  asOf,
  caption,
}: {
  items: Schemas["PackageListItem"][];
  asOf: string | undefined;
  caption: string;
}) {
  return (
    <ul aria-label={caption} className="@xl:hidden">
      {items.map((p) => (
        <li
          key={p.id}
          className="border-border hover:bg-surface-2 relative border-b px-3 py-2.5 text-sm last:border-b-0"
        >
          <div className="flex items-baseline justify-between gap-3">
            <Link
              href={`/packages/${p.id}`}
              className="focus-visible:ring-ring rounded-sm font-medium tabular-nums outline-none after:absolute after:inset-0 focus-visible:ring-2"
            >
              {p.invoice_number ?? packagesText.columns.processing}
            </Link>
            <span className="text-text-2 text-xs tabular-nums">
              <Age days={problemDays(p, asOf)} />
            </span>
          </div>
          <div className="text-text-3 flex flex-wrap gap-x-1 text-xs tabular-nums">
            <span>{p.customer.name}</span>
            <span aria-hidden>·</span>
            {p.total ? <Money {...p.total} /> : <span>{t.notExtracted}</span>}
          </div>
          <div className="mt-1.5 flex flex-wrap items-center gap-x-2 gap-y-1">
            <PackageStatusBadge status={p.status} />
            {p.blocking.length > 0 && (
              <span className="min-w-0 text-xs">
                <Discrepancy blocking={p.blocking} />
              </span>
            )}
          </div>
        </li>
      ))}
    </ul>
  );
}
