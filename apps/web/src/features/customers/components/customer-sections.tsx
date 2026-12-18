"use client";

import { formatDateTime } from "@payproof/api-client/format";
import { profileText as t } from "@payproof/api-client/i18n";
import Link from "next/link";
import type { ReactNode } from "react";
import { PackageStatusBadge } from "@/components/status/status-badges";
import { QueryError } from "@/components/ui/query-error";
import { SkeletonText } from "@/components/ui/skeleton";
import { usePackageList } from "@/features/packages/queries";
import { useCustomerHistory } from "../queries";

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="flex flex-col gap-3">
      <h2 className="text-text text-base font-semibold">{title}</h2>
      {children}
    </section>
  );
}

const fieldLabel = (field: string) => (t.fields as Record<string, string>)[field] ?? field;
const actionLabel = (action: string) =>
  (t.historyAction as Record<string, string>)[action] ?? action;

/** Profile events of a customer, newest first: who did what, when, and which fields changed. */
export function CustomerHistory({ customerId }: { customerId: string }) {
  const history = useCustomerHistory(customerId);
  return (
    <Section title={t.sections.history}>
      {history.isPending ? (
        <SkeletonText lines={3} />
      ) : history.isError ? (
        <QueryError error={history.error} onRetry={() => void history.refetch()} />
      ) : history.data.length === 0 ? (
        <p className="text-text-2 text-sm">{t.historyEmpty}</p>
      ) : (
        <ol className="flex flex-col">
          {history.data.map((e) => (
            <li key={e.id} className="border-border flex flex-col gap-1 border-t py-2 text-sm">
              <span className="font-medium">{actionLabel(e.action)}</span>
              <span className="text-text-3 text-xs">
                {`${e.actor?.full_name ?? t.historySystem} · `}
                <time dateTime={e.at}>{formatDateTime(e.at)}</time>
              </span>
              {e.changes.length > 0 && (
                <ul className="text-text-2 text-xs">
                  {e.changes.map((c) => (
                    <li key={c.field}>
                      {t.historyChange(
                        fieldLabel(c.field),
                        c.before ?? t.empty,
                        c.after ?? t.empty,
                      )}
                    </li>
                  ))}
                </ul>
              )}
            </li>
          ))}
        </ol>
      )}
    </Section>
  );
}

/** The five most recently changed packages of the customer, with a link to the filtered list. */
export function RelatedPackages({ customerId }: { customerId: string }) {
  const list = usePackageList({ customer_id: customerId, limit: 5 });
  return (
    <Section title={t.sections.packages}>
      {list.isPending ? (
        <SkeletonText lines={3} />
      ) : list.isError ? (
        <QueryError error={list.error} onRetry={() => void list.refetch()} />
      ) : list.data.items.length === 0 ? (
        <p className="text-text-2 text-sm">{t.packagesEmpty}</p>
      ) : (
        <>
          <ul className="flex flex-col">
            {list.data.items.slice(0, 5).map((p) => (
              <li
                key={p.id}
                className="border-border flex items-center justify-between gap-3 border-t py-2 text-sm"
              >
                <Link
                  href={`/packages/${p.id}`}
                  className="font-semibold hover:underline pointer-coarse:inline-flex pointer-coarse:min-h-11 pointer-coarse:items-center"
                >
                  {p.invoice_number ?? p.id}
                </Link>
                <PackageStatusBadge status={p.status} />
              </li>
            ))}
          </ul>
          <Link
            href={`/packages?customer_id=${customerId}`}
            className="text-primary w-fit text-sm font-medium hover:underline"
          >
            {t.packagesOpen}
          </Link>
        </>
      )}
    </Section>
  );
}

/** An honest placeholder for something not built yet: no fake data, no actions. */
export function NotConnectedSection({ title, body }: { title: string; body: string }) {
  return (
    <Section title={title}>
      <p>
        <span className="bg-surface-2 border-border text-text-2 rounded-sm border px-1.5 py-0.5 text-xs font-medium">
          {t.notConnected}
        </span>
      </p>
      <p className="text-text-2 text-sm">{body}</p>
    </Section>
  );
}
