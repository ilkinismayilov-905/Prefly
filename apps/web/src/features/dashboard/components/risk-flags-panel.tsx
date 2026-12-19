import type { Schemas } from "@payproof/api-client";
import { ruleShort } from "@payproof/api-client/i18n";
import Link from "next/link";
import { Panel } from "@/components/ui/layout";
import { registryHref } from "../drilldown";
import type { DashFilters } from "../filters";
import { risksText as t } from "../texts-risks";

type Dashboard = Schemas["Dashboard"];

/** Flags only where the server counted a failing/unknown rule or an invalidated approval. */
export function RiskFlagsPanel({
  ruleCounts,
  approvals,
  filters,
}: {
  filters?: DashFilters;
  ruleCounts: Dashboard["rule_counts"];
  approvals: Dashboard["recent_approvals"];
}) {
  const ruleRisks = ruleCounts.filter((r) => r.fail > 0 || r.unknown > 0);
  const invalid = approvals.filter((a) => !a.valid);
  return (
    <Panel title={t.title}>
      {ruleRisks.length === 0 && invalid.length === 0 ? (
        <p className="text-text-2 text-sm">{t.none}</p>
      ) : (
        <ul className="flex flex-col gap-1 text-sm">
          {ruleRisks.map((r) => (
            <li key={r.rule_id}>
              <Link
                href={registryHref(filters ?? {}, { issue: r.rule_id })}
                className="text-brand hover:underline pointer-coarse:inline-flex pointer-coarse:min-h-11 pointer-coarse:items-center"
              >
                {t.ruleRisk(r.rule_id, r.fail, r.unknown)}
              </Link>{" "}
              <span className="text-text-2">
                {(ruleShort as Record<string, string>)[r.rule_id]}
              </span>
            </li>
          ))}
          {invalid.map((a) => (
            <li key={`${a.package.id}-${a.version}`}>
              <Link
                href={`/packages/${a.package.id}`}
                className="text-brand hover:underline pointer-coarse:inline-flex pointer-coarse:min-h-11 pointer-coarse:items-center"
              >
                {t.invalidApproval(a.package.invoice_number, a.version)}
              </Link>
            </li>
          ))}
        </ul>
      )}
      <p className="text-text-3 mt-2 text-xs">{t.note}</p>
    </Panel>
  );
}
