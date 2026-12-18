import { customersText as t } from "@payproof/api-client/i18n";
import { ArrowRight } from "lucide-react";
import type { RuleChange } from "../rules";

const value = (v: boolean | string | null) =>
  v === null
    ? t.priceExact
    : typeof v === "boolean"
      ? v
        ? t.required
        : t.notRequired
      : v.replace(".", ",");

/** "Field: before → after", one line per change (form preview and history). */
export function RuleChanges({ changes }: { changes: RuleChange[] }) {
  return (
    <ul className="flex flex-col gap-0.5 text-xs">
      {changes.map((c) => (
        <li key={c.key} className="flex flex-wrap items-center gap-1">
          <span className="text-text-2">{`${t.ruleName[c.key]}:`}</span>
          <span className="text-text-3 line-through">{value(c.from)}</span>
          <ArrowRight aria-label="→" className="text-text-3 size-3" />
          <b className="font-medium tabular-nums">{value(c.to)}</b>
        </li>
      ))}
    </ul>
  );
}
