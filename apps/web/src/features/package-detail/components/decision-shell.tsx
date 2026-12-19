"use client";

import type { ApiError, Schemas } from "@payproof/api-client";
import { actionLabel, decisionText as t } from "@payproof/api-client/i18n";
import { RefreshCw } from "lucide-react";
import { Dialog } from "radix-ui";
import { useState, type FormEvent, type ReactNode } from "react";
import { Button } from "@/components/ui/button";
import { Banner } from "@/components/ui/layout";
import { useRestoreFocus } from "@/components/ui/restore-focus";
import { useBoundVersion } from "../approval";

/** The 403 the server gives when the maker-checker policy forbids this person to decide. */
export const isSeparationOfDuties = (error: ApiError | null) =>
  error?.status === 403 && error.details.reason === "SEPARATION_OF_DUTIES";

/** Server answer a decision dialog explains inline (version conflicts have their own banner). */
export function DecisionError({ error }: { error: ApiError | null }) {
  if (!error || error.code === "VERSION_CONFLICT") return null;
  return (
    <Banner
      tone="danger"
      role="alert"
      title={isSeparationOfDuties(error) ? t.sodTitle : error.message}
    >
      {isSeparationOfDuties(error) && t.sodBody}
    </Banner>
  );
}

/**
 * A decision is bound to the version and rule set the person looked at. When the package moves
 * (live event, refetch or a 409 on submit) the dialog stops; opening the latest version rebinds
 * and the person must press the decision button again — nothing is sent on their behalf.
 */
export function useDecisionGuard(pkg: Schemas["PackageDetail"]) {
  const { seen, newer, rebind } = useBoundVersion(pkg);
  const [conflict, setConflict] = useState(false);
  return {
    seen,
    changed: Boolean(newer) || conflict,
    /** Call with the mutation error: a 409 VERSION_CONFLICT stops the dialog. */
    onError: (error: ApiError) => error.code === "VERSION_CONFLICT" && setConflict(true),
    reopen: () => void rebind().then(() => setConflict(false)),
  };
}

interface Props {
  title: string;
  description: string;
  outcome: string;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onSubmit: () => void;
  submitLabel: string;
  pendingLabel: string;
  pending: boolean;
  /** The package moved under the dialog: submit is off until the latest version is opened. */
  changed: boolean;
  onReopen: () => void;
  error: ApiError | null;
  destructive?: boolean;
  children: ReactNode;
}

/** Shared frame of the return / reject dialogs: focus-trapped, labelled, keyboard friendly. */
export function DecisionShell(p: Props) {
  const focus = useRestoreFocus();
  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (!p.pending && !p.changed) p.onSubmit();
  };
  return (
    <Dialog.Root open={p.open} onOpenChange={(o) => p.pending || p.onOpenChange(o)}>
      <Dialog.Portal>
        <Dialog.Overlay className="bg-overlay fixed inset-0 z-50" />
        <Dialog.Content
          {...focus}
          className="bg-surface border-border shadow-3 fixed top-1/2 left-1/2 z-50 flex max-h-[calc(100dvh-32px)] w-[min(560px,calc(100%-32px))] -translate-x-1/2 -translate-y-1/2 flex-col rounded-xl border"
        >
          <form onSubmit={submit} noValidate className="flex min-h-0 flex-col">
            <div className="px-6 pt-5 pb-3">
              <Dialog.Title className="text-xl font-semibold">{p.title}</Dialog.Title>
              <Dialog.Description className="text-text-2 text-sm">
                {p.description}
              </Dialog.Description>
            </div>
            <div className="flex flex-col gap-3 overflow-auto px-6 pb-4">
              {p.changed && (
                <Banner
                  tone="warning"
                  role="alert"
                  title={t.changedTitle}
                  actions={
                    <Button type="button" variant="outline" onClick={p.onReopen}>
                      <RefreshCw aria-hidden />
                      {t.openLatest}
                    </Button>
                  }
                >
                  {t.changedBody}
                </Banner>
              )}
              <DecisionError error={p.error} />
              <p className="bg-surface-2 rounded-md p-3 text-sm">{p.outcome}</p>
              {p.children}
            </div>
            <div className="border-border flex flex-wrap justify-end gap-2 border-t px-6 py-4">
              <Dialog.Close asChild>
                <Button type="button" variant="outline" size="lg">
                  {actionLabel.cancel}
                </Button>
              </Dialog.Close>
              <Button
                type="submit"
                size="lg"
                variant={p.destructive ? "destructive" : "default"}
                aria-disabled={p.pending || p.changed}
              >
                {p.pending ? p.pendingLabel : p.submitLabel}
              </Button>
            </div>
          </form>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
