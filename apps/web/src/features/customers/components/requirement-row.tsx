import { customersText as t } from "@payproof/api-client/i18n";
import { CircleCheck, CircleMinus, type LucideIcon } from "lucide-react";
import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

/**
 * One document requirement: what it is, which checks it drives, and its state — a switch for the
 * approver, the state in words for everyone else (no disabled controls to puzzle over).
 */
export function RequirementRow({
  icon: Icon,
  label,
  rules,
  hint,
  note,
  checked,
  onChange,
  nested = false,
}: {
  icon: LucideIcon;
  label: string;
  rules: string;
  hint: string;
  note?: ReactNode;
  checked: boolean;
  /** Absent: read-only. */
  onChange?: (checked: boolean) => void;
  nested?: boolean;
}) {
  const body = (
    <span className="min-w-0 grow">
      <span className="flex flex-wrap items-baseline gap-x-2">
        <b className="text-sm font-medium">{label}</b>
        <span className="text-text-3 font-mono text-[11px]">{rules}</span>
      </span>
      <span className="text-text-3 block text-xs">{hint}</span>
      {note && (
        <span className="text-text-2 bg-warning-bg mt-1 block rounded-sm px-1.5 py-1 text-xs">
          {note}
        </span>
      )}
    </span>
  );
  const row = cn("flex items-start gap-3 py-2.5", nested && "border-border ml-7 border-l pl-3");
  if (!onChange) {
    const State = checked ? CircleCheck : CircleMinus;
    return (
      <div className={row}>
        <Icon aria-hidden className="text-text-3 mt-0.5 size-4 shrink-0" />
        {body}
        <span className="text-text-2 inline-flex shrink-0 items-center gap-1 text-xs">
          <State aria-hidden className={cn("size-3.5", checked ? "text-success" : "text-text-3")} />
          {checked ? t.required : t.notRequired}
        </span>
      </div>
    );
  }
  // the wrapper takes the list divider, the label the focus ring
  return (
    <div>
      <label
        className={cn(
          row,
          "has-focus-visible:ring-ring cursor-pointer rounded-md has-focus-visible:ring-2",
        )}
      >
        <Icon aria-hidden className="text-text-3 mt-0.5 size-4 shrink-0" />
        {body}
        <input
          type="checkbox"
          role="switch"
          checked={checked}
          onChange={(e) => onChange(e.target.checked)}
          className="accent-brand mt-0.5 size-4 shrink-0 pointer-coarse:size-6"
        />
      </label>
    </div>
  );
}
