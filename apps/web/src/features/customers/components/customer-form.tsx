"use client";

import type { Schemas } from "@payproof/api-client";
import { Dialog } from "radix-ui";
import { useRestoreFocus } from "@/components/ui/restore-focus";
import { FormBody } from "./customer-form-body";

type Customer = Schemas["Customer"];

export function CustomerForm({
  customer,
  open,
  onOpenChange,
  onSaved,
}: {
  customer?: Customer;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onSaved?: (c: Customer) => void;
}) {
  const focus = useRestoreFocus();
  return (
    <Dialog.Root open={open} onOpenChange={onOpenChange}>
      <Dialog.Portal>
        <Dialog.Overlay className="bg-overlay fixed inset-0 z-50" />
        <Dialog.Content
          {...focus}
          className="bg-surface border-border shadow-3 fixed top-1/2 left-1/2 z-50 flex max-h-[calc(100dvh-32px)] w-[min(560px,calc(100%-32px))] -translate-x-1/2 -translate-y-1/2 flex-col rounded-xl border"
        >
          <FormBody customer={customer} onClose={() => onOpenChange(false)} onSaved={onSaved} />
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
