"use client";

import type { Schemas } from "@payproof/api-client";
import type { ReactNode } from "react";
import { Panel } from "@/components/ui/layout";
import { groupingText as t } from "../texts-grouping";
import { reviewText } from "../texts-review";

type Group = Schemas["UploadProposedGroup"];

/**
 * One card per invoice — the server never merges invoices and neither does this view. Customer
 * evidence is shown as a proposal; with several candidates the person has to choose (`renderGroup`
 * is where the choice and the confirm button go).
 */
export function GroupingView({
  proposal,
  renderGroup,
}: {
  proposal: Schemas["UploadProposal"];
  renderGroup?: (group: Group) => ReactNode;
}) {
  const name = (id: string) => proposal.files.find((f) => f.file_id === id)?.file_name ?? id;
  const customer = (g: Group) => {
    if (g.customer_id)
      return t.customer(
        g.customer_candidates.find((c) => c.customer_id === g.customer_id)?.name ?? "",
      );
    return g.customer_candidates.length > 1
      ? t.candidates(g.customer_candidates.map((c) => c.name).join(", "))
      : t.noCustomer;
  };
  return (
    <Panel title={t.title}>
      <p className="text-text-2 mb-2 text-xs">{t.separate}</p>
      {proposal.groups.length === 0 && <p className="text-sm">{t.none}</p>}
      <ul className="flex flex-col gap-3">
        {proposal.groups.map((g) => (
          <li key={g.invoice_file_id} className="border-border rounded-md border p-3">
            <h3 className="text-sm font-semibold">{t.group(name(g.invoice_file_id))}</h3>
            <p className="text-text-3 text-xs">
              {t.facts(g.invoice_number, g.po_number, g.invoice_date)}
            </p>
            {g.links.length > 0 && (
              <ul aria-label={t.linked} className="mt-1 text-sm">
                {g.links.map((l) => (
                  <li key={l.file_id}>
                    {`${reviewText.kind[l.kind]}: ${name(l.file_id)} (${t.link[l.reason]})`}
                  </li>
                ))}
              </ul>
            )}
            <p className="mt-1 text-sm">{g.package_id ? t.created : customer(g)}</p>
            {renderGroup?.(g)}
          </li>
        ))}
      </ul>
      {proposal.unassigned.length > 0 && (
        <>
          <h3 className="mt-3 text-sm font-semibold">{t.unassigned}</h3>
          <ul className="text-sm">
            {proposal.unassigned.map((u) => (
              <li key={u.file_id}>{`${name(u.file_id)}: ${t.why[u.reason]}`}</li>
            ))}
          </ul>
        </>
      )}
    </Panel>
  );
}
