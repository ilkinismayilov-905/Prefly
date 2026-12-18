"use client";

import type { Schemas } from "@payproof/api-client";
import { duplicateText as t, packageStatusLabel } from "@payproof/api-client/i18n";
import Link from "next/link";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Field, fieldInput } from "@/components/ui/form-field";
import { Banner } from "@/components/ui/layout";

const MIN_REASON = 10;

export interface DuplicateWarningProps {
  matches: Schemas["DuplicateMatch"][];
  /** present once a soft similarity was dismissed */
  dismissal?: Schemas["DuplicateReview"]["dismissal"];
  /** EDIT_PACKAGE; without it a soft match shows no dismiss form */
  canDismiss?: boolean;
  onDismiss?: (reason: string) => void;
  dismissing?: boolean;
  failed?: boolean;
}

function MatchRow({ m }: { m: Schemas["DuplicateMatch"] }) {
  return (
    <li className="flex flex-wrap items-center gap-x-2 gap-y-1 text-sm">
      <Link
        href={`/packages/${m.package_id}`}
        className="font-semibold hover:underline pointer-coarse:inline-flex pointer-coarse:min-h-11 pointer-coarse:items-center"
      >
        {t.open(m.invoice_number)}
      </Link>
      <span className="text-text-3 text-xs">
        {t.version(m.version_no)} · {packageStatusLabel[m.status]}
      </span>
      {m.reasons.map((r) => (
        <span
          key={r}
          className="bg-surface-2 border-border rounded-full border px-2 py-0.5 text-xs"
        >
          {t.reason[r]}
        </span>
      ))}
    </li>
  );
}

function DismissForm({
  onDismiss,
  dismissing,
  failed,
}: Pick<DuplicateWarningProps, "dismissing" | "failed"> & {
  onDismiss: (reason: string) => void;
}) {
  const [text, setText] = useState("");
  const reason = text.trim();
  const tooShort = text.length > 0 && reason.length < MIN_REASON;
  return (
    <form
      className="flex flex-col gap-2"
      onSubmit={(e) => {
        e.preventDefault();
        if (reason.length >= MIN_REASON && !dismissing) onDismiss(reason);
      }}
    >
      <Field label={t.dismissLabel} hint={t.dismissHint} error={tooShort ? t.tooShort : null}>
        {(id, describedBy) => (
          <textarea
            id={id}
            rows={2}
            value={text}
            aria-invalid={tooShort || undefined}
            aria-describedby={describedBy}
            onChange={(e) => setText(e.target.value)}
            className={fieldInput}
          />
        )}
      </Field>
      {failed && <p className="text-danger text-sm">{t.failed}</p>}
      <div>
        <Button type="submit" size="sm" disabled={reason.length < MIN_REASON || dismissing}>
          {dismissing ? t.dismissing : t.dismiss}
        </Button>
      </div>
    </form>
  );
}

/** Possible duplicates of this package. A hard match (same file/number) can never be dismissed. */
export function DuplicateWarning({
  matches,
  dismissal,
  canDismiss,
  onDismiss,
  dismissing,
  failed,
}: DuplicateWarningProps) {
  if (matches.length === 0) return null;
  const hard = matches.some((m) => m.hard);
  const list = (
    <ul className="mt-2 flex flex-col gap-1">
      {matches.map((m) => (
        <MatchRow key={m.package_id} m={m} />
      ))}
    </ul>
  );
  if (hard) {
    return (
      <Banner tone="danger" role="alert" title={t.hardTitle}>
        {t.hardBody}
        {list}
      </Banner>
    );
  }
  if (dismissal) {
    return (
      <div className="border-border bg-surface-2 rounded-md border px-3 py-2.5">
        <p className="text-text-2 text-sm">
          {t.dismissed(dismissal.reason, dismissal.by.full_name)}
        </p>
        {list}
      </div>
    );
  }
  return (
    <Banner tone="warning" title={t.softTitle}>
      {t.softBody}
      {list}
      {canDismiss && onDismiss && (
        <div className="mt-3">
          <DismissForm onDismiss={onDismiss} dismissing={dismissing} failed={failed} />
        </div>
      )}
    </Banner>
  );
}
