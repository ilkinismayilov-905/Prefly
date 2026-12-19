"use client";

import type { Schemas } from "@payproof/api-client";
import { formatDateTime, formatMoney } from "@payproof/api-client/format";
import { insightText as t } from "@payproof/api-client/i18n";
import Link from "next/link";
import { Panel } from "@/components/ui/layout";
import { drilldownHref, type InsightKind, type InsightScope } from "../insights";
import { Grid, Tile } from "./insight-tile";

const OPEN = ["NEEDS_FIX", "NEEDS_REVIEW"] as const;
const money = (list: Schemas["CurrencyTotal"][]) =>
  list.length ? list.map((c) => formatMoney(c.total)).join(" · ") : "–";

/** Role summaries: what each role looks at first. Figures come from the server, never computed here. */
export function RoleSummary({
  kind,
  dashboard,
  scope,
  meId,
}: {
  kind: InsightKind;
  dashboard: Schemas["Dashboard"];
  scope: InsightScope;
  meId?: string;
}) {
  const m = dashboard.metrics;
  const counts = dashboard.status_counts;
  const title = t[kind].title;
  return (
    <Panel title={title}>
      {kind === "operator" && (
        <Grid>
          <Tile
            label={t.operator.mine}
            href={drilldownHref(scope, { status: [...OPEN], owner_id: meId, sort: "-problem_age" })}
          >
            →
          </Tile>
          <Tile
            label={t.operator.fix}
            href={drilldownHref(scope, { status: ["NEEDS_FIX"], sort: "-problem_age" })}
          >
            {counts.NEEDS_FIX}
          </Tile>
          <Tile label={t.operator.recent} href={drilldownHref(scope, { sort: "-updated_at" })}>
            {dashboard.package_count}
          </Tile>
          {m && (
            <Tile
              label={t.operator.overdue}
              href="/tasks"
              note={t.operator.overdueSub(m.overdue_tasks.package_count)}
            >
              {m.overdue_tasks.task_count}
            </Tile>
          )}
        </Grid>
      )}
      {kind === "approver" && (
        <Grid>
          <Tile
            label={t.approver.queue}
            href={drilldownHref(scope, { status: ["READY_FOR_APPROVAL"], sort: "-updated_at" })}
          >
            {counts.READY_FOR_APPROVAL}
          </Tile>
          <Tile
            label={t.approver.ready}
            href={drilldownHref(scope, { status: ["READY_FOR_APPROVAL"] })}
          >
            {money(dashboard.ready_amounts)}
          </Tile>
          <Tile
            label={t.approver.blocked}
            href={drilldownHref(scope, { status: [...OPEN], sort: "-problem_age" })}
            note={t.approver.blockedNote}
          >
            {m ? money(m.blocked.invoice_value) : money(dashboard.open_problem_amounts)}
          </Tile>
          <Tile
            label={t.approver.processing}
            href={drilldownHref(scope, { status: ["APPROVED_READY", "EXPORTED"] })}
            note={
              m?.timings.processing && t.approver.processingSub(m.timings.processing.sample_count)
            }
          >
            {m?.timings.processing
              ? t.metrics.hours(m.timings.processing.average_hours)
              : t.approver.none}
          </Tile>
        </Grid>
      )}
      {kind === "auditor" && (
        <div className="flex flex-col gap-3">
          <Grid>
            <Tile label={t.auditor.audit} href="/audit">
              →
            </Tile>
            <Tile label={t.auditor.rules} href="/rules">
              →
            </Tile>
          </Grid>
          <section aria-label={t.auditor.recent}>
            <h3 className="mb-1 text-sm font-medium">{t.auditor.recent}</h3>
            {dashboard.recent_approvals.length === 0 ? (
              <p className="text-text-3 text-sm">{t.auditor.noRecent}</p>
            ) : (
              <ul className="divide-border divide-y text-sm">
                {dashboard.recent_approvals.map((a) => (
                  <li
                    key={`${a.package.id}-${a.version}`}
                    className="flex flex-wrap gap-x-3 py-1.5"
                  >
                    <Link
                      href={`/packages/${a.package.id}`}
                      className="inline-flex items-center font-medium underline pointer-coarse:min-h-11"
                    >
                      {a.package.invoice_number}
                    </Link>
                    <span className="text-text-2">
                      {a.approver.full_name} · {formatDateTime(a.approved_at)}
                    </span>
                    <span className="tabular-nums">{formatMoney(a.total)}</span>
                    <span className="text-text-3">
                      {a.valid ? t.auditor.recentValid : t.auditor.recentInvalid}
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </section>
          {dashboard.rule_counts.length > 0 && (
            <section aria-label={t.auditor.topIssue}>
              <ul className="flex flex-wrap gap-2 text-sm">
                {dashboard.rule_counts.map((r) => (
                  <li key={r.rule_id}>
                    <Link
                      href={drilldownHref(scope, { status: [...OPEN], issue: r.rule_id })}
                      className="border-border hover:bg-hover inline-flex items-center rounded-md border px-2 py-1 pointer-coarse:min-h-11"
                    >
                      {t.auditor.risk(r.rule_id, r.fail, r.unknown)}
                    </Link>
                  </li>
                ))}
              </ul>
              <p className="text-text-3 mt-1 text-xs">{t.auditor.riskNote}</p>
            </section>
          )}
        </div>
      )}
    </Panel>
  );
}
