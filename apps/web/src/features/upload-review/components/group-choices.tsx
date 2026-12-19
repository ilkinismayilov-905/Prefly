"use client";

import type { Schemas } from "@payproof/api-client";
import { Field, fieldInput } from "@/components/ui/form-field";
import type { GroupChoice } from "../confirm-api";
import { choicesText as t } from "../texts-choices";

export type Option = { id: string; label: string };

function Pick({
  label,
  value,
  options,
  empty,
  onChange,
}: {
  label: string;
  value: string;
  options: Option[];
  empty: string;
  onChange: (v: string) => void;
}) {
  return (
    <Field label={label}>
      {(id) => (
        <select
          id={id}
          value={value}
          className={fieldInput}
          onChange={(e) => onChange(e.target.value)}
        >
          <option value="">{empty}</option>
          {options.map((o) => (
            <option key={o.id} value={o.id}>
              {o.label}
            </option>
          ))}
        </select>
      )}
    </Field>
  );
}

/** Customer, responsible and the optional order / delivery note of one invoice group. */
export function GroupChoices({
  files,
  customers,
  users,
  choice,
  taken,
  onChange,
}: {
  files: Schemas["UploadClassifiedFile"][];
  customers: Option[];
  users: Option[];
  choice: GroupChoice;
  /** Files picked in other groups: one file belongs to one package. */
  taken: Set<string>;
  onChange: (next: GroupChoice) => void;
}) {
  const of = (kind: Schemas["UploadDocumentKind"], current: string): Option[] =>
    files
      .filter(
        (f) => f.kind === kind && !f.package_id && (f.file_id === current || !taken.has(f.file_id)),
      )
      .map((f) => ({ id: f.file_id, label: f.file_name }));
  const set = (key: keyof GroupChoice) => (v: string) => onChange({ ...choice, [key]: v });
  return (
    <div className="grid gap-2 sm:grid-cols-2">
      <Pick
        label={t.customer}
        value={choice.customer}
        options={customers}
        empty={t.choose}
        onChange={set("customer")}
      />
      <Pick
        label={t.owner}
        value={choice.owner}
        options={users}
        empty={t.choose}
        onChange={set("owner")}
      />
      <Pick
        label={t.order}
        value={choice.order}
        options={of("ORDER", choice.order)}
        empty={t.none}
        onChange={set("order")}
      />
      <Pick
        label={t.delivery}
        value={choice.delivery}
        options={of("DELIVERY_NOTE", choice.delivery)}
        empty={t.none}
        onChange={set("delivery")}
      />
    </div>
  );
}
