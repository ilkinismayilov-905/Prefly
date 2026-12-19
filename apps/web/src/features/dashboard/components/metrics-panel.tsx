"use client";

import type { Schemas } from "@payproof/api-client";
import { formatMoney } from "@payproof/api-client/format";
import { insightText as t } from "@payproof/api-client/i18n";
import Link from "next/link";
import type { ReactNode } from "react";
import { Banner, Panel } from "@/components/ui/layout";
import { drilldownHref, mismatchNote, type InsightScope } from "../insights";
import { Grid, Tile } from "./insight-tile";

const OPEN = ["NEEDS_FIX", "NEEDS_REVIEW"] as const;

const How = ({ children }: { children: ReactNode }) => (
  <details className="text-text-3 mt-1 text-xs">
    <summary className="cursor-pointer">{t.metrics.how}</summary>
    <p className="mt-1">{children}</p>
  </details>
);

const Duration = ({ stat }: { stat: Schemas["DurationStat"] | null }) =>
  stat ? (
    <>
      {t.metrics.hours(stat.average_hours)}{" "}
      <span className="text-text-3 text-xs font-normal">
        ({t.metrics.samples(stat.sample_count)})
      </span>
    </>
  ) : (
    <span className="text-text-3 text-sm font-normal">{t.metrics.noData}</span>
  );

/** Metrics of the filtered packages: how each is calculated, where evidence is missing, and where to click. */
export function MetricsPanel({
  metrics,
  scope,
}: {
  metrics: Schemas["DashboardMetrics"] | undefined;
  scope: InsightScope;
}) {
  if (!metrics)
    return (
      <Panel title={t.metrics.title}>
        <p className="text-text-3 text-sm">{t.metrics.missing}</p>
      </Panel>
    );
  const b = metrics.blocked;
  const gap = mismatchNote(b) === "gap";
  return (
    <Panel title={t.metrics.title}>
      <div className="flex flex-col gap-4">
        <section aria-label={t.metrics.totals}>
          <Grid>
            {metrics.currency_totals.length === 0 && (
              <p className="text-text-3 text-sm">{t.metrics.noData}</p>
            )}
            {metrics.currency_totals.map((c) => (
              <Tile
                key={c.total.currency}
                label={`${t.metrics.totalsLabel} · ${c.total.currency}`}
                href={drilldownHref(scope, {})}
                note={t.metrics.packages(c.package_count)}
              >
                {formatMoney(c.total)}
              </Tile>
            ))}
          </Grid>
          <How>{t.metrics.howTotals}</How>
        </section>

        <section aria-label={t.metrics.blockedTitle}>
          <h3 className="mb-1 text-sm font-medium">{t.metrics.blockedTitle}</h3>
          <Grid>
            <Tile
              label={t.metrics.blockedValue}
              href={drilldownHref(scope, { status: [...OPEN], sort: "-problem_age" })}
              note={t.metrics.packages(b.package_count)}
            >
              {b.invoice_value.length
                ? b.invoice_value.map((v) => formatMoney(v.total)).join(" · ")
                : "–"}
            </Tile>
            <Tile
              label={t.metrics.mismatch}
              href={drilldownHref(scope, { status: [...OPEN], issue: "R-005" })}
            >
              {b.measurable_mismatch.length ? (
                b.measurable_mismatch.map((x) => formatMoney(x.amount)).join(" · ")
              ) : (
                <span className="text-text-3 text-sm font-normal">{t.metrics.mismatchNone}</span>
              )}
            </Tile>
          </Grid>
          {gap && (
            <Banner
              tone="warning"
              className="mt-2"
              title={t.metrics.gap(b.unmeasured_package_count)}
            />
          )}
          <How>{t.metrics.howBlocked}</How>
        </section>

        <section aria-label={t.metrics.timings}>
          <h3 className="mb-1 text-sm font-medium">{t.metrics.timings}</h3>
          <Grid>
            <Tile
              label={t.metrics.processing}
              href={drilldownHref(scope, { status: ["APPROVED_READY", "EXPORTED"] })}
            >
              <Duration stat={metrics.timings.processing} />
            </Tile>
            <Tile label={t.metrics.firstResolution} href={drilldownHref(scope, {})}>
              <Duration stat={metrics.timings.first_resolution} />
            </Tile>
            <Tile label={t.metrics.lastResolution} href={drilldownHref(scope, {})}>
              <Duration stat={metrics.timings.last_resolution} />
            </Tile>
            <Tile label={t.metrics.overdue} href="/tasks">
              {t.metrics.overdueValue(
                metrics.overdue_tasks.task_count,
                metrics.overdue_tasks.package_count,
              )}
            </Tile>
          </Grid>
          <How>{`${t.metrics.howTimings} ${t.metrics.howOverdue}`}</How>
        </section>

        {metrics.problem_customers.length > 0 && (
          <section aria-label={t.metrics.customers}>
            <h3 className="mb-1 text-sm font-medium">{t.metrics.customers}</h3>
            <ul className="divide-border divide-y text-sm">
              {metrics.problem_customers.map((c) => (
                <li key={c.customer.id} className="flex flex-wrap gap-x-3 py-1.5">
                  <Link
                    href={drilldownHref(scope, {
                      status: [...OPEN],
                      customer_id: c.customer.id,
                      sort: "-problem_age",
                    })}
                    className="inline-flex items-center font-medium underline pointer-coarse:min-h-11"
                  >
                    {c.customer.name}
                  </Link>
                  <span className="text-text-2">
                    {t.metrics.customerRow(c.blocked_package_count, c.overdue_task_count)}
                  </span>
                  <span className="tabular-nums">
                    {c.blocked_value.map((v) => formatMoney(v.total)).join(" · ")}
                  </span>
                </li>
              ))}
            </ul>
          </section>
        )}
      </div>
    </Panel>
  );
}
