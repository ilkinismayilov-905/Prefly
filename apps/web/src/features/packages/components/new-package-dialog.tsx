"use client";

import { ApiError, type Schemas } from "@payproof/api-client";
import { actionLabel, documentTypeLabel, packagesText } from "@payproof/api-client/i18n";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Upload } from "lucide-react";
import { useRouter } from "next/navigation";
import { Dialog } from "radix-ui";
import { useState, type FormEvent } from "react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Field, fieldInput as input } from "@/components/ui/form-field";
import { Banner } from "@/components/ui/layout";
import { useRestoreFocus } from "@/components/ui/restore-focus";
import { useMe } from "@/features/auth";
import { useCustomers } from "@/features/customers";
import { useAssignableUsers } from "@/features/users";
import { demoFiles } from "@/lib/api";
import { matchesOf } from "@/features/package-detail/duplicate-matches";
import { DuplicateWarning } from "@/features/package-detail/components/duplicate-warning";
import { fieldHelp } from "../field-help";
import { createPackageRequest, follow, waitForJob, type NewPackageInput } from "../new-package";
import { DemoSetPicker } from "./demo-set-picker";

type Slot = "invoice" | "order" | "delivery";
const SLOTS: Slot[] = ["invoice", "order", "delivery"];

export function NewPackageDialog({
  open,
  onOpenChange,
}: {
  open: boolean;
  onOpenChange: (o: boolean) => void;
}) {
  const router = useRouter();
  const client = useQueryClient();
  const focus = useRestoreFocus();
  const customers = useCustomers();
  const users = useAssignableUsers();
  const me = useMe().data;
  const mock = demoFiles();
  // a demo set names its customer; the id is resolved once the customer list has loaded
  const [choice, setCustomer] = useState<{ id?: string; name?: string }>({});
  const customer = choice.id ?? customers.data?.find((c) => c.name === choice.name)?.id ?? "";
  const [owner, setOwner] = useState<string | null>(null);
  const [files, setFiles] = useState<Partial<Record<Slot, File>>>({});
  const [key, setKey] = useState(() => crypto.randomUUID());
  const [shown, setShown] = useState(false);
  const [refused, setRefused] = useState<{
    message: string;
    matches: Schemas["DuplicateMatch"][];
  } | null>(null);
  const ownerId = owner ?? (users.data?.some((u) => u.id === me?.id) ? me!.id : "");

  const create = useMutation({
    mutationFn: async (body: NewPackageInput) => {
      const accepted = await createPackageRequest(body);
      // no package: the job will only report why (e.g. a duplicate invoice)
      return { accepted, failed: accepted.package_id ? null : await waitForJob(accepted.job_id) };
    },
  });

  const t = packagesText.dialog;
  const errors = {
    customer: customer ? null : t.customerRequired,
    owner: ownerId ? null : t.ownerRequired,
    invoice: files.invoice ? null : t.invoiceRequired,
  };
  const show = (e: string | null) => (shown ? e : null);
  const change = (next: Partial<Record<Slot, File>>) => {
    setFiles(next);
    setKey(crypto.randomUUID()); // different files = a different intent
    setRefused(null);
  };

  const submit = (e: FormEvent) => {
    e.preventDefault();
    setShown(true);
    if (errors.customer || errors.owner || errors.invoice || create.isPending) return;
    create.mutate(
      {
        customerId: customer,
        ownerId,
        files: { ...files, invoice: files.invoice! },
        idempotencyKey: key,
      },
      {
        onSuccess: ({ accepted, failed }) => {
          if (!accepted.package_id)
            return setRefused({
              message: failed?.error?.message ?? t.notCreated,
              matches: matchesOf(failed?.error?.details),
            });
          const label = files.invoice!.name.replace(/\.[^.]+$/, "");
          onOpenChange(false);
          router.push(`/packages/${accepted.package_id}`);
          toast.info(t.created(label));
          void follow(client, accepted.job_id, accepted.package_id, label);
        },
        // the API refuses a known duplicate right away (409) and names the existing package
        onError: (error) => {
          if (error instanceof ApiError && error.code === "DUPLICATE_INVOICE")
            setRefused({ message: error.message, matches: matchesOf(error.details) });
        },
      },
    );
  };

  return (
    <Dialog.Root open={open} onOpenChange={(o) => create.isPending || onOpenChange(o)}>
      <Dialog.Portal>
        <Dialog.Overlay className="bg-overlay fixed inset-0 z-50" />
        <Dialog.Content
          {...focus}
          className="bg-surface border-border shadow-3 fixed top-1/2 left-1/2 z-50 flex max-h-[calc(100dvh-32px)] w-[min(620px,calc(100%-32px))] -translate-x-1/2 -translate-y-1/2 flex-col rounded-xl border"
        >
          <form onSubmit={submit} noValidate className="flex min-h-0 flex-col">
            <div className="px-6 pt-5 pb-3">
              <Dialog.Title className="text-xl font-semibold">{t.title}</Dialog.Title>
              <Dialog.Description className="text-text-2 text-sm">
                {t.description}
              </Dialog.Description>
            </div>
            <div className="flex flex-col gap-3 overflow-auto px-6 pb-4">
              {mock && (
                <DemoSetPicker
                  invoice={files.invoice?.name}
                  onPick={(name, picked) => {
                    setCustomer({ name });
                    change(picked);
                  }}
                />
              )}
              <Field label={t.customer} error={show(errors.customer)}>
                {(id, d) => (
                  <select
                    id={id}
                    value={customer}
                    onChange={(e) => setCustomer({ id: e.target.value })}
                    aria-invalid={Boolean(show(errors.customer)) || undefined}
                    aria-describedby={d}
                    className={input}
                  >
                    <option value="">{t.choose}</option>
                    {customers.data?.map((c) => (
                      <option key={c.id} value={c.id}>
                        {c.name}
                      </option>
                    ))}
                  </select>
                )}
              </Field>
              {SLOTS.map((slot) => (
                <Field
                  key={slot}
                  label={
                    slot === "invoice"
                      ? t.required(documentTypeLabel[slot])
                      : t.optional(documentTypeLabel[slot])
                  }
                  error={slot === "invoice" ? show(errors.invoice) : null}
                  hint={files[slot]?.name}
                >
                  {(id, d) => (
                    <>
                      <p id={`${id}-help`} className="text-text-2 text-xs">
                        {fieldHelp[slot]}
                      </p>
                      <input
                        id={id}
                        type="file"
                        accept="application/pdf,image/*,.xlsx,.csv"
                        onChange={(e) => change({ ...files, [slot]: e.target.files?.[0] })}
                        aria-invalid={
                          (slot === "invoice" && Boolean(show(errors.invoice))) || undefined
                        }
                        aria-describedby={[d, `${id}-help`].filter(Boolean).join(" ")}
                        className={input}
                      />
                    </>
                  )}
                </Field>
              ))}
              <Field label={t.owner} error={show(errors.owner)}>
                {(id, d) => (
                  <select
                    id={id}
                    value={ownerId}
                    onChange={(e) => setOwner(e.target.value)}
                    aria-invalid={Boolean(show(errors.owner)) || undefined}
                    aria-describedby={d}
                    className={input}
                  >
                    <option value="">{t.choose}</option>
                    {users.data?.map((u) => (
                      <option key={u.id} value={u.id}>{`${u.full_name} — ${u.title}`}</option>
                    ))}
                  </select>
                )}
              </Field>
              {refused && refused.matches.length > 0 && (
                <DuplicateWarning matches={refused.matches} />
              )}
              {refused && refused.matches.length === 0 && (
                <Banner tone="warning" role="alert" title={refused.message}>
                  {t.duplicate}
                </Banner>
              )}
            </div>
            <div className="border-border flex flex-wrap justify-end gap-2 border-t px-6 py-4">
              <Dialog.Close asChild>
                <Button type="button" variant="outline" size="lg">
                  {actionLabel.cancel}
                </Button>
              </Dialog.Close>
              <Button type="submit" size="lg" aria-disabled={create.isPending}>
                <Upload aria-hidden />
                {create.isPending ? t.sending : t.submit}
              </Button>
            </div>
          </form>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
