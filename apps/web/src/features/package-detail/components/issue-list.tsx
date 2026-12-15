import type { Schemas } from "@payproof/api-client";
import { formatMoney } from "@payproof/api-client/format";
import { checkOutcomeLabel, checksText, reviewText as t } from "@payproof/api-client/i18n";
import { ChevronRight, CircleCheck } from "lucide-react";
import { useId } from "react";
import { CheckOutcomeBadge, statusIcons } from "@/components/status/status-badges";
import { cn } from "@/lib/utils";
import { computedDifference, groupChecks, rowsForCheck } from "../review";
import { DocumentValues } from "./document-values";
import type { SourceSelection } from "./evidence-pane";
import { IssueActions, type Fixable } from "./issue-actions";
import { Sources } from "./issue-sources";

type Pkg = Schemas["PackageDetail"];
type Check = Schemas["CheckResult"];

const ICON_COLOR = {
  PASS: "text-success",
  FAIL: "text-danger",
  UNKNOWN: "text-warning",
  NOT_APPLICABLE: "text-neutral",
} as const;

interface Props {
  pkg: Pkg;
  selected: string | null;
  onSelect: (check: Check | null) => void;
  onSource: (selection: SourceSelection) => void;
  onFix: (fix: Fixable, check: Check) => void;
  onTask?: (check: Check) => void;
}

function Issue({ check: c, open, ...props }: { check: Check; open: boolean } & Props) {
  const id = useId();
  const rows = open ? rowsForCheck(props.pkg, c) : [];
  const diff = computedDifference(c);
  return (
    <li className={cn("border-border border-t first:border-t-0", open && "bg-surface-2/60")}>
      <button
        type="button"
        aria-expanded={open}
        aria-controls={id}
        onClick={() => props.onSelect(open ? null : c)}
        className="hover:bg-surface-2 focus-visible:ring-ring flex w-full items-start gap-2 px-3 py-2 text-left outline-none focus-visible:ring-2 focus-visible:ring-inset"
      >
        <ChevronRight
          aria-hidden
          className={cn(
            "text-text-3 mt-1 size-4 shrink-0 transition-transform",
            open && "rotate-90",
          )}
        />
        <span className="min-w-0 grow">
          <span className="flex flex-wrap items-center gap-x-2 gap-y-1">
            <CheckOutcomeBadge status={c.outcome} />
            <span className="text-text-3 font-mono text-xs">{c.rule_id}</span>
            <span className="text-sm font-medium">{c.title}</span>
          </span>
          <span className={cn("text-text-2 mt-0.5 block text-xs", !open && "line-clamp-1")}>
            {c.message}
          </span>
        </span>
      </button>
      {open && (
        <div id={id} className="flex flex-col gap-2.5 px-3 pb-3 pl-9">
          {rows.length ? (
            <DocumentValues
              rows={rows}
              rule={c.rule_id}
              confirmedOrder={props.pkg.link.confirmed}
              onSource={props.onSource}
            />
          ) : (
            <p className="text-text-3 text-xs">{t.noValues}</p>
          )}
          {diff && (
            <p className="text-xs">
              <span className="text-text-2">{`${t.difference}: `}</span>
              <b className="tabular-nums">{formatMoney(diff.amount, diff.currency)}</b>
            </p>
          )}
          <div>
            <h4 className="text-text-3 mb-1 text-xs">{t.sources}</h4>
            <Sources pkg={props.pkg} check={c} onSource={props.onSource} />
          </div>
          <IssueActions check={c} pkg={props.pkg} onFix={props.onFix} onTask={props.onTask} />
        </div>
      )}
    </li>
  );
}

const Compact = ({ check: c }: { check: Check }) => {
  const Icon = statusIcons.outcome[c.outcome];
  return (
    <li className="border-border flex gap-2 border-t px-3 py-1.5 text-xs">
      <Icon aria-hidden className={cn("mt-px size-3.5 shrink-0", ICON_COLOR[c.outcome])} />
      <span>
        <span className="text-text-3 font-mono">{c.rule_id}</span> {c.title}
        <span className="text-text-3">{` — ${checkOutcomeLabel[c.outcome].toLowerCase()}`}</span>
        <span className="text-text-3 block">{c.message}</span>
      </span>
    </li>
  );
};

function Fold({
  title,
  open,
  children,
}: {
  title: string;
  open?: boolean;
  children: React.ReactNode;
}) {
  return (
    <details open={open} className="group border-border border-t">
      <summary className="text-text-2 hover:bg-surface-2 flex cursor-pointer list-none items-center gap-1 px-3 py-2 text-xs font-medium">
        <ChevronRight aria-hidden className="size-3.5 transition-transform group-open:rotate-90" />
        {title}
      </summary>
      {children}
    </details>
  );
}

/** Blocking results first; each opens to the disputed values and their sources. */
export function IssueList(props: Props) {
  const headingId = useId();
  const { issues, cascade, rest } = groupChecks(props.pkg);
  return (
    <section aria-labelledby={headingId} className="bg-surface border-border rounded-md border">
      <div className="border-border flex items-baseline justify-between gap-2 border-b px-3 py-2">
        <h2 id={headingId} className="text-sm font-semibold">
          {t.issues}
        </h2>
        <span className="text-text-3 text-xs tabular-nums">
          {`${t.issuesCount(issues.length)} · ${checksText.ruleSet(props.pkg.requirement_set.version, props.pkg.checks.length)}`}
        </span>
      </div>
      {issues.length ? (
        <ul>
          {issues.map((c) => (
            <Issue key={c.rule_id} check={c} open={props.selected === c.rule_id} {...props} />
          ))}
        </ul>
      ) : (
        <p className="flex items-start gap-2 px-3 py-3 text-sm">
          <CircleCheck aria-hidden className="text-success mt-0.5 size-4 shrink-0" />
          <span>
            <b className="font-medium">{t.noIssuesTitle}</b>
            <span className="text-text-2 block text-xs">{t.noIssuesBody}</span>
          </span>
        </p>
      )}
      {cascade.length > 0 && (
        <Fold title={t.cascade(cascade.length)}>
          <p className="text-text-3 px-3 pb-1 text-xs">{t.cascadeBody}</p>
          <ul>
            {cascade.map((c) => (
              <Compact key={c.rule_id} check={c} />
            ))}
          </ul>
        </Fold>
      )}
      <Fold title={t.passed(rest.length)} open={!issues.length}>
        <ul>
          {rest.map((c) => (
            <Compact key={c.rule_id} check={c} />
          ))}
        </ul>
      </Fold>
    </section>
  );
}
