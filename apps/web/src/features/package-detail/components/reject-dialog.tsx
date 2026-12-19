"use client";

import type { Schemas } from "@payproof/api-client";
import { decisionText as t } from "@payproof/api-client/i18n";
import { useState } from "react";
import { toast } from "sonner";
import { Field, fieldInput as input } from "@/components/ui/form-field";
import { useRejectPackage } from "../decisions";
import { DecisionShell, useDecisionGuard } from "./decision-shell";

interface Props {
  pkg: Schemas["PackageDetail"];
  open: boolean;
  onOpenChange: (open: boolean) => void;
}

/** Reject the current version: a reason is required; the version is never approved or exported. */
export function RejectDialog({ pkg, open, onOpenChange }: Props) {
  const reject = useRejectPackage(pkg.id);
  const guard = useDecisionGuard(pkg);
  const [reason, setReason] = useState("");
  const [shown, setShown] = useState(false);
  const error = reason.trim().length >= 5 ? null : t.reasonShort;

  const submit = () => {
    setShown(true);
    if (error) return;
    reject.mutate(
      {
        expected_version: guard.seen.version,
        expected_requirement_set_version: guard.seen.ruleSet,
        reason: reason.trim(),
      },
      {
        onSuccess: (d) => {
          onOpenChange(false);
          toast.success(t.rejected(pkg.invoice_number, d.package_version));
        },
        onError: guard.onError,
      },
    );
  };

  return (
    <DecisionShell
      title={t.rejectTitle(pkg.invoice_number)}
      description={pkg.customer.name}
      outcome={t.outcomeReject}
      open={open}
      onOpenChange={onOpenChange}
      onSubmit={submit}
      submitLabel={t.rejectAction}
      pendingLabel={t.rejecting}
      pending={reject.isPending}
      changed={guard.changed}
      onReopen={guard.reopen}
      error={reject.error}
      destructive
    >
      <Field label={t.reason} error={shown ? error : null}>
        {(id, d) => (
          <textarea
            id={id}
            value={reason}
            onChange={(e) => setReason(e.target.value)}
            rows={3}
            maxLength={2000}
            aria-invalid={Boolean(shown && error) || undefined}
            aria-describedby={d}
            className={input}
          />
        )}
      </Field>
    </DecisionShell>
  );
}
