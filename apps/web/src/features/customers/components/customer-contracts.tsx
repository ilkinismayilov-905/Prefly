"use client";

import { profileText as t } from "@payproof/api-client/i18n";
import type { ReactNode } from "react";
import { QueryError } from "@/components/ui/query-error";
import { SkeletonText } from "@/components/ui/skeleton";
import { useCustomerContracts } from "../queries";
import { ContractReviewItems } from "./contract-review-items";

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="flex flex-col gap-3">
      <h2 className="text-text text-base font-semibold">{title}</h2>
      {children}
    </section>
  );
}

/** Contract versions of a customer, showing version, status, effective dates, and filename. */
export function ContractsSection({ customerId }: { customerId: string }) {
  const contracts = useCustomerContracts(customerId);
  return (
    <Section title={t.sections.contract}>
      {contracts.isPending ? (
        <SkeletonText lines={3} />
      ) : contracts.isError ? (
        <QueryError error={contracts.error} onRetry={() => void contracts.refetch()} />
      ) : contracts.data.length === 0 ? (
        <p className="text-text-2 text-sm">{t.contractsEmpty}</p>
      ) : (
        <ol className="flex flex-col">
          {contracts.data.map((c) => (
            <li key={c.version} className="border-border flex flex-col gap-1 border-t py-2 text-sm">
              <div className="flex items-center justify-between gap-2">
                <span className="font-medium">
                  {t.contractLabels.version}: {c.version}
                </span>
                <span className="text-text-2 text-xs">
                  {t.contractLabels.status}: {c.status}
                </span>
              </div>
              <span className="text-text-2 text-xs">
                {t.contractLabels.effectiveDates}:{" "}
                {c.effective_to ? `${c.effective_from} – ${c.effective_to}` : c.effective_from}
              </span>
              <span className="text-text-3 text-xs">
                {t.contractLabels.fileName}: {c.filename}
              </span>
            </li>
          ))}
        </ol>
      )}
      <ContractReviewItems customerId={customerId} />
    </Section>
  );
}
