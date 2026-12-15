import type { Schemas } from "@payproof/api-client";
import { bakuDaysBetween } from "@payproof/api-client/format";
import { checkOutcomeLabel, queueText as t, ruleShort } from "@payproof/api-client/i18n";
import { statusIcons } from "@/components/status/status-badges";
import { cn } from "@/lib/utils";

type Item = Schemas["PackageListItem"];

const OUTCOME_COLOR = { FAIL: "text-danger", UNKNOWN: "text-warning" } as const;

/** The first primary blocker, named by its rule, with its outcome in words (never colour alone). */
export function Discrepancy({ blocking }: { blocking: Item["blocking"] }) {
  const [first, ...rest] = blocking;
  if (!first) return <span className="text-text-3">{t.noDiscrepancy}</span>;
  const Icon = statusIcons.outcome[first.outcome];
  const short = (ruleShort as Record<string, string>)[first.rule_id] ?? first.rule_id;
  return (
    <span
      className="inline-flex min-w-0 items-center gap-1.5"
      title={blocking.map((b) => `${b.rule_id} ${checkOutcomeLabel[b.outcome]}`).join(" · ")}
    >
      <Icon aria-hidden className={cn("size-3.5 shrink-0", OUTCOME_COLOR[first.outcome])} />
      <span className="text-text-3 font-mono text-xs">{first.rule_id}</span>
      <span className="truncate">{short}</span>
      <span className="text-text-3 text-xs whitespace-nowrap">
        {checkOutcomeLabel[first.outcome].toLowerCase()}
        {rest.length > 0 && ` · ${t.discrepancyMore(rest.length)}`}
      </span>
    </span>
  );
}

/** Days in a problem state, counted to the dashboard's clock (not the browser's). */
export const problemDays = (p: Item, asOf: string | undefined) =>
  p.problem_since && asOf ? bakuDaysBetween(p.problem_since, asOf) : null;

export function Age({ days }: { days: number | null }) {
  if (days === null) return <span className="text-text-3">—</span>;
  return (
    <>
      <span aria-hidden>{t.days(days)}</span>
      <span className="sr-only">{t.daysSr(days)}</span>
    </>
  );
}
