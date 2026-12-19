"use client";

import type { Schemas } from "@payproof/api-client";
import { decisionText as t } from "@payproof/api-client/i18n";
import { useState } from "react";
import { toast } from "sonner";
import { Field, fieldInput as input } from "@/components/ui/form-field";
import { addDays, bakuToday } from "@/features/tasks/helpers";
import { useAssignableUsers } from "@/features/users";
import { useReturnForRevision } from "../decisions";
import { DecisionShell, useDecisionGuard } from "./decision-shell";

interface Props {
  pkg: Schemas["PackageDetail"];
  open: boolean;
  onOpenChange: (open: boolean) => void;
}

/** Return the current version to the operator: why, who, what work, by when (all required). */
export function ReturnDialog({ pkg, open, onOpenChange }: Props) {
  const users = useAssignableUsers();
  const ret = useReturnForRevision(pkg.id);
  const guard = useDecisionGuard(pkg);
  const today = bakuToday();
  const [reason, setReason] = useState("");
  const [who, setWho] = useState("");
  const [work, setWork] = useState("");
  const [due, setDue] = useState(() => addDays(today, 2));
  const [shown, setShown] = useState(false);

  const errors = {
    reason: reason.trim().length >= 5 ? null : t.reasonShort,
    who: who ? null : t.errWho,
    work: work.trim().length >= 5 ? null : t.workShort,
    due: !due ? t.errDue : due < today ? t.errDuePast : null,
  };
  const show = (e: string | null) => (shown ? e : null);

  const submit = () => {
    setShown(true);
    if (Object.values(errors).some(Boolean)) return;
    ret.mutate(
      {
        expected_version: guard.seen.version,
        expected_requirement_set_version: guard.seen.ruleSet,
        reason: reason.trim(),
        responsible_user_id: who,
        required_work: work.trim(),
        due_date: due,
      },
      {
        onSuccess: (d) => {
          onOpenChange(false);
          toast.success(t.returned(pkg.invoice_number, d.package_version));
        },
        onError: guard.onError,
      },
    );
  };

  return (
    <DecisionShell
      title={t.returnTitle(pkg.invoice_number)}
      description={pkg.customer.name}
      outcome={t.outcomeReturn}
      open={open}
      onOpenChange={onOpenChange}
      onSubmit={submit}
      submitLabel={t.returnAction}
      pendingLabel={t.returning}
      pending={ret.isPending}
      changed={guard.changed}
      onReopen={guard.reopen}
      error={ret.error}
    >
      <Field label={t.reason} error={show(errors.reason)}>
        {(id, d) => (
          <textarea
            id={id}
            value={reason}
            onChange={(e) => setReason(e.target.value)}
            rows={3}
            maxLength={2000}
            aria-invalid={Boolean(show(errors.reason)) || undefined}
            aria-describedby={d}
            className={input}
          />
        )}
      </Field>
      <Field label={t.responsible} error={show(errors.who)}>
        {(id, d) => (
          <select
            id={id}
            value={who}
            onChange={(e) => setWho(e.target.value)}
            aria-invalid={Boolean(show(errors.who)) || undefined}
            aria-describedby={d}
            className={input}
          >
            <option value="">{t.pick}</option>
            {users.data?.map((u) => (
              <option key={u.id} value={u.id}>{`${u.full_name} — ${u.title}`}</option>
            ))}
          </select>
        )}
      </Field>
      <Field label={t.requiredWork} error={show(errors.work)}>
        {(id, d) => (
          <textarea
            id={id}
            value={work}
            onChange={(e) => setWork(e.target.value)}
            rows={2}
            maxLength={2000}
            aria-invalid={Boolean(show(errors.work)) || undefined}
            aria-describedby={d}
            className={input}
          />
        )}
      </Field>
      <Field label={t.dueDate} error={show(errors.due)}>
        {(id, d) => (
          <input
            id={id}
            type="date"
            value={due}
            min={today}
            onChange={(e) => setDue(e.target.value)}
            aria-invalid={Boolean(show(errors.due)) || undefined}
            aria-describedby={d}
            className={input}
          />
        )}
      </Field>
    </DecisionShell>
  );
}
