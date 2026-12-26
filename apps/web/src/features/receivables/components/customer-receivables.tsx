"use client";

import Link from "next/link";
import { QueryError } from "@/components/ui/query-error";
import { SkeletonText } from "@/components/ui/skeleton";
import { useReceivableReport } from "../queries";
import { reportText as t } from "../report-texts";
import { reportSearch } from "../report-url";
import { ReportTotals } from "./report-totals";

/** A customer's receivables on its profile: totals per currency and the way to the full report. */
export function CustomerReceivables({ customerId }: { customerId: string }) {
  const report = useReceivableReport({ customer_id: customerId, limit: 1 });
  return (
    <section className="flex flex-col gap-3">
      <h2 className="text-text text-base font-semibold">{t.profileTitle}</h2>
      {report.isPending ? (
        <SkeletonText lines={2} />
      ) : report.isError ? (
        <QueryError error={report.error} onRetry={() => void report.refetch()} />
      ) : report.data.total_count === 0 ? (
        <p className="text-text-2 text-sm">{t.profileEmpty}</p>
      ) : (
        <>
          <ReportTotals totals={report.data.totals} />
          <Link
            href={`/receivables${reportSearch({ customer_id: customerId })}`}
            className="text-brand text-sm underline-offset-2 hover:underline"
          >
            {t.profileAll}
          </Link>
        </>
      )}
    </section>
  );
}
