import { customersText as t, ruleTitle } from "@payproof/api-client/i18n";
import { CircleCheck, CircleDashed, CircleMinus, type LucideIcon } from "lucide-react";
import { cn } from "@/lib/utils";
import { coverage, type CoverageState, type Rules } from "../rules";

const ICON: Record<CoverageState, { Icon: LucideIcon; className: string }> = {
  checked: { Icon: CircleCheck, className: "text-success" },
  with_delivery: { Icon: CircleDashed, className: "text-warning" },
  off: { Icon: CircleMinus, className: "text-text-3" },
};

/** The checks this rule set switches on, as the form changes; state in words, not colour. */
export function RuleCoverage({ rules, changed }: { rules: Rules; changed?: Rules }) {
  const before = changed ? new Map(coverage(changed).map((c) => [c.rule, c.state])) : null;
  return (
    <table className="w-full text-xs">
      <caption className="text-text-2 pb-1.5 text-left text-xs font-semibold">
        {t.coverageTitle}
      </caption>
      <tbody>
        {coverage(rules).map(({ rule, state }) => {
          const { Icon, className } = ICON[state];
          const moved = before && before.get(rule) !== state;
          return (
            <tr key={rule} className={cn("border-border border-t", moved && "bg-brand-50")}>
              <th scope="row" className="py-1 pr-2 text-left font-normal">
                <span className="text-text-3 font-mono">{rule}</span>{" "}
                <span className={cn(state === "off" && "text-text-3")}>
                  {(ruleTitle as Record<string, string>)[rule] ?? rule}
                </span>
              </th>
              <td className="py-1 text-right whitespace-nowrap">
                <span className="inline-flex items-center gap-1">
                  <Icon aria-hidden className={cn("size-3.5", className)} />
                  {t.coverageState[state]}
                </span>
              </td>
            </tr>
          );
        })}
      </tbody>
    </table>
  );
}
