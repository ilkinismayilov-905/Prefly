import type { Schemas } from "@payproof/api-client";
import { ChevronRight, Eye } from "lucide-react";
import Link from "next/link";
import type { ReactNode } from "react";
import { DateTime, Money } from "@/components/format";
import { PackageStatusBadge } from "@/components/status/status-badges";
import { detailText as t, reviewText, ruleShort, shellText } from "@payproof/api-client/i18n";

type Pkg = Schemas["PackageDetail"];

const Fact = ({ label, children }: { label: string; children: ReactNode }) => (
  <div className="flex gap-1">
    <dt className="text-text-3">{label}</dt>
    <dd className="text-text tabular-nums">{children}</dd>
  </div>
);

/** Breadcrumb, invoice reference with status, the facts a reviewer needs, and the actions. */
export function PackageHeader({
  pkg,
  actions,
  readOnly = false,
}: {
  pkg: Pkg;
  actions?: ReactNode;
  /** The role can only look: said once here, instead of disabled buttons everywhere. */
  readOnly?: boolean;
}) {
  const title = pkg.invoice_number ?? t.processingTitle;
  return (
    <div className="border-border flex flex-col gap-2 border-b pb-3">
      <nav aria-label={t.breadcrumb} className="text-text-3 flex items-center gap-1 text-xs">
        <Link
          href="/packages"
          className="hover:text-text focus-visible:ring-ring rounded-sm outline-none hover:underline focus-visible:ring-2"
        >
          {shellText.nav.packages}
        </Link>
        <ChevronRight aria-hidden className="size-3" />
        <span aria-current="page">{title}</span>
      </nav>
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <h1 className="text-xl font-semibold tracking-tight tabular-nums">{title}</h1>
            <PackageStatusBadge status={pkg.status} />
            <span className="text-text-3 text-xs tabular-nums">{t.version(pkg.version)}</span>
            {readOnly && (
              <span
                title={reviewText.readOnlyHint}
                className="border-border text-text-2 inline-flex items-center gap-1 rounded-sm border px-1.5 py-px text-xs"
              >
                <Eye aria-hidden className="size-3.5" />
                {reviewText.readOnly}
                <span className="sr-only">{` — ${reviewText.readOnlyHint}`}</span>
              </span>
            )}
          </div>
          <dl
            aria-label={t.meta}
            className="text-text-2 mt-1 flex flex-wrap gap-x-4 gap-y-1 text-sm"
          >
            <Fact label={reviewText.customer}>{pkg.customer.name}</Fact>
            {pkg.total && (
              <Fact label={t.amount}>
                <Money {...pkg.total} />
              </Fact>
            )}
            {pkg.invoice_date && (
              <Fact label={t.date}>
                <DateTime value={pkg.invoice_date} format="date" />
              </Fact>
            )}
            <Fact label={t.ruleSet}>{`v${pkg.requirement_set.version}`}</Fact>
            <Fact label={t.owner}>{pkg.owner.full_name}</Fact>
          </dl>
          {pkg.summary.blocking.length > 0 && (
            <p className="text-danger mt-1 text-sm">
              <b className="font-medium">{t.blockedBy}</b>{" "}
              {pkg.summary.blocking
                .map(
                  (b) =>
                    `${b.rule_id} ${ruleShort[b.rule_id as keyof typeof ruleShort] ?? ""} (${t.blockedOutcome[b.outcome]})`,
                )
                .join(" · ")}
            </p>
          )}
        </div>
        {actions && <div className="flex flex-wrap gap-1.5">{actions}</div>}
      </div>
    </div>
  );
}
