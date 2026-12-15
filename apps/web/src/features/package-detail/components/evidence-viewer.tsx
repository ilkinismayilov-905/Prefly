"use client";

import type { Schemas } from "@payproof/api-client";
import {
  actionLabel,
  detailText,
  documentTypeLabel,
  evidenceText as t,
} from "@payproof/api-client/i18n";
import { Check, X } from "lucide-react";
import { Dialog } from "radix-ui";
import { Button } from "@/components/ui/button";
import { useRestoreFocus } from "@/components/ui/restore-focus";
import { sourceOf } from "../review";
import { SourcePreview } from "./source-preview";

type Pkg = Schemas["PackageDetail"];

interface Props {
  pkg: Pkg;
  evidence: Schemas["Evidence"] | null;
  label: string;
  onClose: () => void;
  /** R-008 review: the viewer becomes the place where a person confirms the signature. */
  signature?: { onConfirm: () => void; pending: boolean };
}

/** Shows where a value comes from: page, quote and — when known — the highlighted area. */
export function EvidenceViewer({ pkg, evidence, label, onClose, signature }: Props) {
  const focus = useRestoreFocus(); // opened from state, not a Dialog.Trigger
  const source = evidence && sourceOf(pkg, evidence.document_version_id);
  return (
    <Dialog.Root
      open={Boolean(evidence)}
      onOpenChange={(open) => open || signature?.pending || onClose()}
    >
      <Dialog.Portal>
        <Dialog.Overlay className="bg-overlay fixed inset-0 z-50" />
        <Dialog.Content
          {...focus}
          className="bg-surface border-border fixed top-1/2 left-1/2 z-50 flex max-h-[calc(100dvh-32px)] w-[min(760px,calc(100%-32px))] -translate-x-1/2 -translate-y-1/2 flex-col rounded-lg border"
        >
          {evidence && source && (
            <>
              <div className="flex items-start justify-between gap-4 px-5 pt-4 pb-3">
                <div>
                  <Dialog.Title className="text-lg font-semibold">
                    {`${documentTypeLabel[source.doc.type]} · ${source.version.file_name} · v${source.version.version_no}`}
                  </Dialog.Title>
                  <Dialog.Description className="text-text-2 text-sm">{`${detailText.page(evidence.page)} · ${label}`}</Dialog.Description>
                </div>
                <Dialog.Close
                  aria-label={actionLabel.close}
                  className="text-text-2 hover:bg-surface-2 focus-visible:ring-ring grid size-10 place-items-center rounded-md outline-none focus-visible:ring-2"
                >
                  <X aria-hidden className="size-5" />
                </Dialog.Close>
              </div>
              <div className="overflow-auto px-5 pb-5">
                <SourcePreview
                  pkg={pkg}
                  evidence={evidence}
                  source={source}
                  signature={Boolean(signature)}
                />
              </div>
              {signature && (
                <div className="border-border flex flex-wrap justify-end gap-2 border-t px-5 py-3">
                  <Dialog.Close asChild>
                    <Button variant="outline" size="lg">
                      {actionLabel.close}
                    </Button>
                  </Dialog.Close>
                  <Button
                    size="lg"
                    aria-disabled={signature.pending}
                    onClick={() => signature.pending || signature.onConfirm()}
                  >
                    <Check aria-hidden />
                    {signature.pending ? t.recording : t.confirmSignature}
                  </Button>
                </div>
              )}
            </>
          )}
          {evidence && !source && (
            // a stale link (e.g. the version list changed meanwhile): still say what is known
            <div className="flex flex-col gap-3 px-6 py-5">
              <Dialog.Title className="text-lg font-semibold">{t.notFound}</Dialog.Title>
              <Dialog.Description asChild>
                <blockquote className="border-brand border-l-4 pl-3">{evidence.quote}</blockquote>
              </Dialog.Description>
              <Dialog.Close asChild>
                <Button variant="outline" className="self-end">
                  {actionLabel.close}
                </Button>
              </Dialog.Close>
            </div>
          )}
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
