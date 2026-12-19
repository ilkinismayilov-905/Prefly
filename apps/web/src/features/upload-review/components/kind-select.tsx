"use client";

import type { Schemas } from "@payproof/api-client";
import { useId } from "react";
import { fieldInput } from "@/components/ui/form-field";
import { reviewText as t } from "../texts-review";

type Kind = Schemas["UploadDocumentKind"];
const KINDS = Object.keys(t.kind) as Kind[];

/**
 * Recognised kind of a clean file, changeable by hand. Nothing is pre-selected when the kind is
 * missing or UNKNOWN is the answer: an AI suggestion is only shown, never applied.
 */
export function KindSelect({
  file,
  onChange,
  disabled,
}: {
  file: Schemas["UploadClassifiedFile"];
  onChange: (kind: Kind) => void;
  disabled?: boolean;
}) {
  const id = useId();
  const note = file.package_id
    ? t.inPackage
    : file.kind === "UNKNOWN" || !file.kind
      ? [file.suggested_kind && t.suggested(t.kind[file.suggested_kind]), t.unknown]
          .filter(Boolean)
          .join(" ")
      : file.kind_source && t.source(file.kind_source);
  return (
    <div className="mt-2 flex flex-col gap-1">
      <label htmlFor={id} className="text-xs font-semibold">
        {t.kindField(file.file_name)}
      </label>
      <select
        id={id}
        value={file.kind ?? ""}
        disabled={disabled || Boolean(file.package_id)}
        aria-describedby={`${id}-note`}
        className={fieldInput}
        onChange={(e) => e.target.value && onChange(e.target.value as Kind)}
      >
        {!file.kind && <option value="">{t.choose}</option>}
        {KINDS.map((k) => (
          <option key={k} value={k}>
            {t.kind[k]}
          </option>
        ))}
      </select>
      <p id={`${id}-note`} className="text-text-3 text-xs">
        {note}
      </p>
    </div>
  );
}
