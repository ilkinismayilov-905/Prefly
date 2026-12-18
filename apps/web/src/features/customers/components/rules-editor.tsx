"use client";

import { formatDate } from "@payproof/api-client/format";
import { customersText as t } from "@payproof/api-client/i18n";
import { Check, Eye } from "lucide-react";
import Link from "next/link";
import { useState, type FormEvent, type ReactNode } from "react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { ConfirmDialog } from "@/components/ui/confirm-dialog";
import { Field, fieldInput } from "@/components/ui/form-field";
import { bakuToday } from "@/features/tasks/helpers";
import { useCreateRequirementSet, useRulePreview } from "../queries";
import { diffRules, parsePriceTolerance, parseTolerance, type Rules } from "../rules";
import { DocumentRequirements, type Flag } from "./document-requirements";
import { RuleCoverage } from "./rule-coverage";
import { RuleHistory } from "./rule-history";
import { ToleranceInput } from "./tolerance-input";
import { SaveSummary } from "./save-summary";
import type { RuledCustomer } from "./rules-screen";

const comma = (v: string) => v.replace(".", ",");

const Section = ({ title, children }: { title: string; children: ReactNode }) => (
  <section className="border-border border-t pt-3 first:border-t-0 first:pt-0">
    <h3 className="text-text-2 mb-1 text-xs font-semibold">{title}</h3>
    {children}
  </section>
);

/**
 * One customer's rule set (prototype `pgRules`): the documents it requires, the checks they
 * switch on, the total tolerance, and — for the approver — a diff and the packages a save would
 * touch. Every save is a new immutable version. Render with `key` = version.
 */
export function RulesEditor({ customer, canSave }: { customer: RuledCustomer; canSave: boolean }) {
  const cur = customer.current_requirements;
  const save = useCreateRequirementSet(customer.id);
  const [flags, setFlags] = useState<Record<Flag, boolean>>({
    require_po: cur.require_po,
    require_delivery: cur.require_delivery,
    require_signature: cur.require_signature,
  });
  const [tolerance, setTolerance] = useState(comma(cur.tolerance));
  const [priceTolerance, setPriceTolerance] = useState(comma(cur.price_tolerance ?? ""));
  const [reason, setReason] = useState("");
  const [ack, setAck] = useState(false);
  const [shown, setShown] = useState(false);
  const [confirming, setConfirming] = useState(false);
  const parsed = parseTolerance(tolerance);
  const parsedPrice = parsePriceTolerance(priceTolerance);
  const next: Rules = {
    ...flags,
    tolerance: parsed ?? cur.tolerance,
    price_tolerance: parsedPrice === undefined ? (cur.price_tolerance ?? null) : parsedPrice,
  };
  const changes = diffRules(cur, next);
  const preview = useRulePreview(
    customer.id,
    {
      ...flags,
      tolerance: next.tolerance,
      ...(next.price_tolerance ? { price_tolerance: next.price_tolerance } : {}),
      effective_from: bakuToday(),
    },
    canSave && changes.length > 0 && Boolean(parsed) && parsedPrice !== undefined,
  );
  // the server's own count; unknown (not loaded / failed) is treated as "needs confirming"
  const impact = preview.data
    ? { recheck: preview.data.affected_packages, approvals: preview.data.approvals_invalidated }
    : null;
  const needsAck = changes.length > 0 && (!impact || impact.recheck > 0 || impact.approvals > 0);
  const errors = {
    tolerance: parsed ? null : t.errTolerance,
    price: parsedPrice === undefined ? t.errPriceTolerance : null,
    ack: !needsAck || ack ? null : t.errImpactAck,
    reason: reason.trim().length >= 10 ? null : t.errReason,
  };
  const set = (key: Flag) =>
    canSave ? (v: boolean) => setFlags({ ...flags, [key]: v }) : undefined;

  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (!canSave) return void toast.warning(t.approverOnly);
    setShown(true);
    if (errors.tolerance || errors.price || errors.reason || save.isPending) return;
    if (!changes.length) return void toast.warning(t.noChange);
    if (errors.ack) return;
    setConfirming(true);
  };
  const reset = () => {
    setFlags({
      require_po: cur.require_po,
      require_delivery: cur.require_delivery,
      require_signature: cur.require_signature,
    });
    setTolerance(comma(cur.tolerance));
    setPriceTolerance(comma(cur.price_tolerance ?? ""));
    setAck(false);
    setShown(false);
  };
  // mutateAsync, not a mutate callback: the saved version re-mounts this card before the
  // refresh ends, and React Query drops callbacks of an unmounted observer
  const confirm = async () => {
    const rs = await save.mutateAsync({
      ...flags,
      tolerance: next.tolerance,
      ...(next.price_tolerance ? { price_tolerance: next.price_tolerance } : {}),
      reason: reason.trim(),
      effective_from: bakuToday(),
      expected_version: cur.version,
    });
    toast.success(t.saved(customer.name, rs.version));
  };

  return (
    <section
      aria-labelledby={`rules-${customer.id}`}
      className="bg-surface border-border flex flex-col gap-4 rounded-md border p-4"
    >
      <header className="flex flex-wrap items-start justify-between gap-2">
        <div className="min-w-0">
          <h2 id={`rules-${customer.id}`} className="text-base font-semibold">
            {customer.name}
          </h2>
          <p className="text-text-3 text-xs tabular-nums">
            {t.ids(customer.external_id, customer.voen)}
          </p>
          <p className="text-text-2 mt-0.5 text-xs">
            <b className="text-text font-medium">{t.version(cur.version)}</b>
            {` · ${t.effective(formatDate(cur.effective_from), cur.approved_by.full_name)}`}
          </p>
        </div>
        <Link
          href={`/packages?customer_id=${customer.id}`}
          className="text-brand focus-visible:ring-ring rounded-sm text-xs font-medium outline-none hover:underline focus-visible:ring-2"
        >
          {t.packagesLink}
        </Link>
      </header>
      {!canSave && (
        <p className="border-border bg-surface-2 text-text-2 flex items-center gap-2 rounded-md border px-3 py-2 text-xs">
          <Eye aria-hidden className="size-3.5 shrink-0" />
          {t.readOnly}
        </p>
      )}
      <form
        onSubmit={submit}
        noValidate
        className="grid items-start gap-4 @3xl:grid-cols-[minmax(0,1fr)_300px]"
      >
        <div className="flex flex-col gap-3">
          <Section title={t.documentsTitle}>
            <DocumentRequirements flags={flags} onChange={set} />
          </Section>
          <Section title={t.toleranceTitle}>
            <p className="text-text-3 mb-2 text-xs">{t.toleranceBody}</p>
            <ToleranceInput
              value={tolerance}
              onChange={canSave ? setTolerance : undefined}
              error={shown ? errors.tolerance : null}
            />
          </Section>
          <Section title={t.priceToleranceTitle}>
            <p className="text-text-3 mb-2 text-xs">{t.priceToleranceBody}</p>
            {canSave ? (
              <Field
                label={t.priceToleranceTitle}
                error={shown ? errors.price : null}
                hint={t.priceToleranceHint}
              >
                {(id, d) => (
                  <input
                    id={id}
                    inputMode="decimal"
                    value={priceTolerance}
                    onChange={(e) => {
                      setPriceTolerance(e.target.value);
                      setAck(false);
                    }}
                    aria-invalid={(shown && Boolean(errors.price)) || undefined}
                    aria-describedby={d}
                    className={`${fieldInput} max-w-40 tabular-nums`}
                  />
                )}
              </Field>
            ) : (
              <p className="text-sm tabular-nums">{priceTolerance || t.priceExact}</p>
            )}
          </Section>
          {canSave && (
            <div className="border-border border-t pt-3">
              <Field label={t.reason} error={shown ? errors.reason : null}>
                {(id, d) => (
                  <textarea
                    id={id}
                    value={reason}
                    onChange={(e) => setReason(e.target.value)}
                    rows={2}
                    maxLength={500}
                    placeholder={t.reasonPlaceholder}
                    aria-invalid={(shown && Boolean(errors.reason)) || undefined}
                    aria-describedby={d}
                    className={fieldInput}
                  />
                )}
              </Field>
            </div>
          )}
        </div>
        <aside className="border-border bg-surface-2/50 flex flex-col gap-3 rounded-md border p-3">
          <RuleCoverage rules={next} changed={canSave ? cur : undefined} />
          {canSave && (
            <SaveSummary
              changes={changes}
              impact={impact}
              failed={preview.isError}
              ack={ack}
              onAck={setAck}
              ackError={shown ? errors.ack : null}
            >
              <div className="flex flex-wrap justify-end gap-1.5">
                {changes.length > 0 && (
                  <Button type="button" variant="ghost" size="sm" onClick={reset}>
                    {t.reset}
                  </Button>
                )}
                <Button type="submit" size="sm" aria-disabled={save.isPending}>
                  <Check aria-hidden />
                  {save.isPending ? t.saving : t.save}
                </Button>
              </div>
            </SaveSummary>
          )}
        </aside>
      </form>
      {/* versions are numbered 1…n, so the current one is also the count */}
      <RuleHistory customerId={customer.id} count={cur.version} />
      <ConfirmDialog
        open={confirming}
        onOpenChange={setConfirming}
        title={t.confirmTitle(customer.name, cur.version + 1)}
        description={t.confirmBody}
        confirmLabel={t.save}
        onConfirm={confirm}
      />
    </section>
  );
}
