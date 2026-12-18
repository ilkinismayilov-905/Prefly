import type { Schemas } from "@payproof/api-client";
import { fieldReviewText as t } from "@payproof/api-client/i18n";
import { CircleAlert, UserCheck } from "lucide-react";

type Field = Schemas["ExtractedField"];

/** Small state marker next to a cell's value: icon + words, never colour alone. */
export function FieldMarker({ field }: { field: Field }) {
  if (field.review_status === "REVIEW_REQUIRED")
    return (
      <span className="text-warning inline-flex items-center gap-1 text-xs font-medium">
        <CircleAlert aria-hidden className="size-3.5 shrink-0" />
        <span className="sr-only">{`${t.reviewMarker}: `}</span>
        {field.review_reason ? t.reason[field.review_reason] : t.reviewMarker}
      </span>
    );
  if (field.review_status === "CORRECTED")
    return (
      <span className="text-info inline-flex items-center gap-1 text-xs font-medium">
        <UserCheck aria-hidden className="size-3.5 shrink-0" />
        {t.manualConfirmed}
      </span>
    );
  return null;
}

/** Compact extraction details: reliability (null = not evaluated), source, adapter and any correction. */
export function FieldDetails({ field }: { field: Field }) {
  const rows: [string, string][] = [
    [t.confidence, field.confidence === null ? t.notEvaluated : t.percent(field.confidence)],
    [t.sourceTypeLabel, t.sourceType[field.source_type]],
  ];
  if (field.adapter_version) rows.push([t.adapter, field.adapter_version]);
  if (field.previous_value !== null) rows.push([t.previous, field.previous_value]);
  if (field.corrected_by) rows.push([t.by, field.corrected_by.full_name]);
  if (field.correction_reason) rows.push([t.why, field.correction_reason]);
  return (
    <dl
      aria-label={t.details}
      className="bg-surface-2 text-text-2 grid grid-cols-[auto_1fr] gap-x-3 gap-y-0.5 rounded-md p-3 text-xs"
    >
      {rows.map(([name, value]) => (
        <div key={name} className="col-span-2 grid grid-cols-subgrid">
          <dt className="font-medium">{name}</dt>
          <dd>{value}</dd>
        </div>
      ))}
    </dl>
  );
}
