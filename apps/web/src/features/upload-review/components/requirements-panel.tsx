"use client";

import type { Schemas } from "@payproof/api-client";
import { Circle, CircleCheck } from "lucide-react";
import type { GroupChoice } from "../confirm-api";
import { requirementsText as t } from "../texts-requirements";

function Item({ label, present }: { label: string; present: boolean }) {
  const Icon = present ? CircleCheck : Circle;
  return (
    <li className="flex items-center gap-1.5 text-sm">
      <Icon aria-hidden className={present ? "text-success size-4" : "text-text-3 size-4"} />
      {label}: {present ? t.done : t.absent}
    </li>
  );
}

/**
 * Two separate lists: what creating the package needs, and what only approval needs. Approval
 * items come from the server's rule-set evidence for the proposed customer — if the person picked
 * another customer, they are unknown and the panel says so instead of guessing.
 */
export function RequirementsPanel({
  group,
  choice,
}: {
  group: Schemas["UploadProposedGroup"];
  choice: GroupChoice;
}) {
  const known = group.rule_set_version !== null && choice.customer === group.customer_id;
  const needed = group.missing.filter((m) => m.stage === "APPROVAL");
  const have = { ORDER: choice.order, DELIVERY_NOTE: choice.delivery } as const;
  return (
    <div className="mt-2 grid gap-3 sm:grid-cols-2">
      <section aria-labelledby={`${group.invoice_file_id}-c`}>
        <h4 id={`${group.invoice_file_id}-c`} className="text-xs font-semibold">
          {t.create}
        </h4>
        <ul>
          <Item label={t.item.customer} present={Boolean(choice.customer)} />
          <Item label={t.item.invoice} present />
          <Item label={t.item.owner} present={Boolean(choice.owner)} />
        </ul>
      </section>
      <section aria-labelledby={`${group.invoice_file_id}-a`}>
        <h4 id={`${group.invoice_file_id}-a`} className="text-xs font-semibold">
          {t.approval}
        </h4>
        {!known ? (
          <p className="text-text-2 text-xs">{t.approvalUnknown}</p>
        ) : needed.length === 0 ? (
          <p className="text-text-2 text-xs">{t.approvalNone}</p>
        ) : (
          <>
            <ul>
              {needed.map((m) => (
                <Item
                  key={m.item}
                  label={t.item[m.item as "ORDER" | "DELIVERY_NOTE"]}
                  present={Boolean(have[m.item as keyof typeof have])}
                />
              ))}
            </ul>
            {needed.some((m) => !have[m.item as keyof typeof have]) && (
              <p className="text-warning text-xs">{t.approvalMissing}</p>
            )}
          </>
        )}
      </section>
    </div>
  );
}
