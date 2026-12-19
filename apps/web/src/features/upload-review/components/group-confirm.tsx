"use client";

import type { Schemas } from "@payproof/api-client";
import Link from "next/link";
import { Button } from "@/components/ui/button";
import { missingForCreate, type GroupChoice } from "../confirm-api";
import { confirmText as t } from "../texts-confirm";
import { requirementsText } from "../texts-requirements";
import { GroupChoices, type Option } from "./group-choices";
import { RequirementsPanel } from "./requirements-panel";

/**
 * Choices, the two requirement lists and the confirm button of one group. The button stays
 * disabled until the customer and the responsible person are chosen; the order and the delivery
 * note never block creation.
 */
export function GroupConfirm({
  group,
  files,
  customers,
  users,
  choice,
  taken,
  pending,
  message,
  onChange,
  onConfirm,
}: {
  group: Schemas["UploadProposedGroup"];
  files: Schemas["UploadClassifiedFile"][];
  customers: Option[];
  users: Option[];
  choice: GroupChoice;
  taken: Set<string>;
  pending: boolean;
  /** Last outcome, read out politely. */
  message?: { text: string; packageId?: string };
  onChange: (next: GroupChoice) => void;
  onConfirm: () => void;
}) {
  const lacking = missingForCreate(choice).map((k) => requirementsText.item[k]);
  const packageId = group.package_id ?? message?.packageId;
  const why = `${group.invoice_file_id}-why`;
  return (
    <div className="mt-2">
      {!group.package_id && (
        <>
          <GroupChoices {...{ files, customers, users, choice, taken, onChange }} />
          <RequirementsPanel group={group} choice={choice} />
          <div className="mt-2 flex flex-wrap items-center gap-2">
            <Button
              type="button"
              disabled={lacking.length > 0 || pending}
              aria-describedby={why}
              onClick={onConfirm}
            >
              {pending ? t.sending : t.confirm}
            </Button>
            <span id={why} className="text-text-3 text-xs">
              {lacking.length > 0 && t.lacking(lacking.join(", "))}
            </span>
          </div>
        </>
      )}
      <p aria-live="polite" className="mt-1 text-sm">
        {message?.text}
      </p>
      {packageId && (
        <Link href={`/packages/${packageId}`} className="text-brand text-sm underline">
          {t.open}
        </Link>
      )}
    </div>
  );
}
