"use client";

import { ApiError, type Schemas } from "@payproof/api-client";
import { profileText } from "@payproof/api-client/i18n";
import { Dialog } from "radix-ui";
import { useState, type FormEvent } from "react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { ConfirmDialog } from "@/components/ui/confirm-dialog";
import { Field, fieldInput as input } from "@/components/ui/form-field";
import { Banner } from "@/components/ui/layout";
import { useCreateCustomer, useUpdateCustomer, type CustomerFields } from "../queries";
import {
  existingNames,
  fieldErrors,
  initial,
  toBody,
  validate,
  type Errors,
  type Key,
  type Values,
} from "./customer-form-model";

type Customer = Schemas["Customer"];
const t = profileText;

export function FormBody({
  customer,
  onClose,
  onSaved,
}: {
  customer?: Customer;
  onClose: () => void;
  onSaved?: (c: Customer) => void;
}) {
  const edit = Boolean(customer);
  const before = initial(customer);
  const create = useCreateCustomer();
  const update = useUpdateCustomer(customer?.id ?? "");
  const pending = create.isPending || update.isPending;
  const [values, setValues] = useState<Values>(before);
  const [shown, setShown] = useState(false);
  const [serverErrors, setServerErrors] = useState<Errors>({});
  const [failure, setFailure] = useState<string | null>(null);
  const [duplicates, setDuplicates] = useState<{
    body: Partial<CustomerFields>;
    names: string[];
  }>();

  const errors = validate(values);
  const error = (k: keyof Values) => (shown ? errors[k] : undefined) ?? serverErrors[k] ?? null;
  const set = (k: keyof Values) => (e: { target: { value: string } }) => {
    setValues((v) => ({ ...v, [k]: e.target.value }));
    setServerErrors((s) => ({ ...s, [k]: undefined }));
  };

  const send = async (body: Partial<CustomerFields>): Promise<Customer | null> => {
    setFailure(null);
    try {
      return edit
        ? await update.mutateAsync(body)
        : await create.mutateAsync(body as CustomerFields);
    } catch (err) {
      if (!(err instanceof ApiError)) throw err;
      if (err.code === "DUPLICATE_VOEN") setDuplicates({ body, names: existingNames(err) });
      else if (err.status === 422 && fieldErrors(err).external_id)
        setServerErrors({ external_id: t.errExternalId });
      else setFailure(err.message);
      return null;
    }
  };

  const done = (saved: Customer | null) => {
    if (!saved) return;
    toast.success(edit ? t.updated : t.created(saved.name));
    onSaved?.(saved);
    onClose();
  };

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setShown(true);
    if (pending || Object.keys(errors).length) return;
    const body = toBody(values, before, edit);
    if (edit && !Object.keys(body).length) return void toast.info(t.noChange);
    done(await send(body));
  };

  const text = (k: Key, id: string, d?: string, extra: Record<string, unknown> = {}) => (
    <input
      id={id}
      value={values[k]}
      onChange={set(k)}
      aria-invalid={Boolean(error(k)) || undefined}
      aria-describedby={d}
      className={input}
      {...extra}
    />
  );

  return (
    <>
      <form onSubmit={submit} noValidate className="flex min-h-0 flex-col">
        <div className="px-6 pt-5 pb-3">
          <Dialog.Title className="text-xl font-semibold">
            {edit ? t.editTitle : t.createTitle}
          </Dialog.Title>
          <Dialog.Description className="sr-only">
            {edit ? t.editTitle : t.createTitle}
          </Dialog.Description>
        </div>
        <div className="flex flex-col gap-3 overflow-auto px-6 pb-4">
          <Field label={t.fields.name} error={error("name")}>
            {(id, d) => text("name", id, d, { maxLength: 200, autoComplete: "off" })}
          </Field>
          <Field label={t.fields.voen} error={error("voen")}>
            {(id, d) =>
              text("voen", id, d, { inputMode: "numeric", maxLength: 10, autoComplete: "off" })
            }
          </Field>
          <Field label={t.fields.external_id} error={error("external_id")} hint={t.externalIdHint}>
            {(id, d) => text("external_id", id, d, { maxLength: 64, autoComplete: "off" })}
          </Field>
          <Field label={t.fields.contact_name} error={error("contact_name")}>
            {(id, d) => text("contact_name", id, d, { maxLength: 200 })}
          </Field>
          <Field label={t.fields.contact_phone} error={error("contact_phone")}>
            {(id, d) => text("contact_phone", id, d, { type: "tel", maxLength: 40 })}
          </Field>
          <Field label={t.fields.finance_email} error={error("finance_email")}>
            {(id, d) => text("finance_email", id, d, { type: "email" })}
          </Field>
          <Field label={t.fields.payment_term_days} error={error("payment_term_days")}>
            {(id, d) => (
              <input
                id={id}
                value={values.payment_term_days}
                onChange={set("payment_term_days")}
                inputMode="numeric"
                aria-invalid={Boolean(error("payment_term_days")) || undefined}
                aria-describedby={d}
                className={input}
              />
            )}
          </Field>
          {failure && <Banner tone="warning" role="alert" title={failure} />}
        </div>
        <div className="border-border flex flex-wrap justify-end gap-2 border-t px-6 py-4">
          <Dialog.Close asChild>
            <Button type="button" variant="outline" size="lg" disabled={pending}>
              {t.cancel}
            </Button>
          </Dialog.Close>
          <Button type="submit" size="lg" disabled={pending}>
            {pending ? t.saving : t.save}
          </Button>
        </div>
      </form>
      <ConfirmDialog
        open={Boolean(duplicates)}
        onOpenChange={(o) => o || setDuplicates(undefined)}
        title={t.duplicateTitle}
        destructive={false}
        confirmLabel={t.duplicateConfirm}
        description={
          <div className="flex flex-col gap-2">
            <p>{t.duplicateBody}</p>
            <ul className="list-disc pl-5 font-semibold">
              {duplicates?.names.map((n, i) => (
                <li key={i}>{n}</li>
              ))}
            </ul>
          </div>
        }
        onConfirm={async () => {
          if (!duplicates) return;
          const saved = await send({ ...duplicates.body, confirm_duplicate_voen: true });
          setDuplicates(undefined);
          done(saved);
        }}
      />
    </>
  );
}
