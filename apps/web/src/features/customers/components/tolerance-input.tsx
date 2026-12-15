import { customersText as t } from "@payproof/api-client/i18n";
import { Field, fieldInput } from "@/components/ui/form-field";
import { cn } from "@/lib/utils";
import { parseTolerance } from "../rules";

const PRESETS = ["0.00", "0.01", "0.05", "0.10", "0.50", "1.00"];
const comma = (v: string) => v.replace(".", ",");

/** R-009 tolerance as typed (comma or dot), with presets; plain text when read-only. */
export function ToleranceInput({
  value: tolerance,
  onChange: setTolerance,
  error,
}: {
  value: string;
  /** Absent: read-only. */
  onChange?: (value: string) => void;
  error: string | null;
}) {
  const parsed = parseTolerance(tolerance);
  if (!setTolerance)
    return (
      <p className="text-sm">
        <span className="text-text-2">{`${t.tolerance}: `}</span>
        <b className="font-medium tabular-nums">{tolerance}</b>
      </p>
    );
  return (
    <div className="flex flex-col gap-2">
      <div role="group" aria-label={t.presets} className="flex flex-wrap gap-1">
        {PRESETS.map((p) => (
          <button
            key={p}
            type="button"
            aria-pressed={parsed === p}
            onClick={() => setTolerance(comma(p))}
            className={cn(
              "border-border text-text-2 hover:bg-surface-2 focus-visible:ring-ring h-7 rounded-md border px-2 text-xs tabular-nums outline-none focus-visible:ring-2 pointer-coarse:min-h-11",
              "aria-pressed:border-brand aria-pressed:text-brand aria-pressed:font-semibold",
            )}
          >
            {comma(p)}
          </button>
        ))}
      </div>
      <Field label={t.tolerance} error={error} hint={t.toleranceHint}>
        {(id, d) => (
          <input
            id={id}
            inputMode="decimal"
            value={tolerance}
            onChange={(e) => setTolerance(e.target.value)}
            aria-invalid={Boolean(error) || undefined}
            aria-describedby={d}
            className={cn(fieldInput, "max-w-40 tabular-nums")}
          />
        )}
      </Field>
    </div>
  );
}
