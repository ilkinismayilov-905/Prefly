"use client";

import type { Schemas } from "@payproof/api-client";
import { formatMoney } from "@payproof/api-client/format";
import { ui } from "@payproof/api-client/i18n";
import { useMutation } from "@tanstack/react-query";
import type { ColumnDef } from "@tanstack/react-table";
import { Download, Wallet } from "lucide-react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { toast } from "sonner";
import { DateTime } from "@/components/format";
import { Button } from "@/components/ui/button";
import { DataTable } from "@/components/ui/data-table";
import { Banner, EmptyState, PageHeader } from "@/components/ui/layout";
import { SkeletonTable } from "@/components/ui/skeleton";
import { Pagination } from "@/features/packages/components/pagination";
import { saveFile } from "@/lib/download";
import { receivableReportCsv, useReceivableReport } from "../queries";
import { reportText as t } from "../report-texts";
import { reportFilters, reportQuery, reportSearch } from "../report-url";
import { ReportFilterBar } from "./report-filters";
import { ReportTotals } from "./report-totals";

type Row = Schemas["ReceivableRow"];

const columns = (): ColumnDef<Row>[] => [
  {
    id: "invoice",
    header: t.col.invoice,
    cell: ({ row: { original: r } }) => (
      <Link
        href={`/packages/${r.package.id}`}
        className="text-brand text-sm font-medium underline-offset-2 hover:underline"
      >
        {r.package.invoice_number}
      </Link>
    ),
  },
  { id: "customer", header: t.col.customer, cell: ({ row }) => row.original.customer.name },
  {
    id: "amount",
    header: t.col.amount,
    meta: { align: "right" },
    cell: ({ row }) => <span className="tabular-nums">{formatMoney(row.original.amount)}</span>,
  },
  {
    id: "balance",
    header: t.col.balance,
    meta: { align: "right" },
    cell: ({ row }) => <span className="tabular-nums">{formatMoney(row.original.balance)}</span>,
  },
  { id: "state", header: t.col.state, cell: ({ row }) => t.state[row.original.paid_state] },
  {
    id: "due",
    header: t.col.due,
    cell: ({ row: { original: r } }) =>
      r.due_date ? <DateTime value={r.due_date} format="date" /> : t.unknownDue,
  },
  {
    id: "late",
    header: t.col.late,
    cell: ({ row: { original: r } }) => (r.overdue_days == null ? "–" : t.days(r.overdue_days)),
  },
  { id: "bucket", header: t.col.bucket, cell: ({ row }) => t.bucket[row.original.aging_bucket] },
];

/** The receivable report: filters live in the URL, totals come from the server per currency. */
export function ReceivableReportScreen() {
  const router = useRouter();
  const filters = reportFilters(new URLSearchParams(useSearchParams().toString()));
  const report = useReceivableReport(reportQuery(filters));
  const csv = useMutation({
    mutationFn: async () => {
      await saveFile(
        "Prefly_debitor.csv",
        new Blob([await receivableReportCsv(reportQuery(filters, { csv: true }))], {
          type: "text/csv",
        }),
      );
      toast.success(t.csvDone);
    },
  });
  const go = (next: typeof filters) =>
    router.push(`/receivables${reportSearch(next)}`, { scroll: false });
  const d = report.data;

  return (
    <div className="flex flex-col gap-3">
      <PageHeader
        title={t.title}
        description={t.description}
        actions={
          <Button
            variant="outline"
            aria-disabled={csv.isPending}
            onClick={() => !csv.isPending && csv.mutate()}
          >
            <Download aria-hidden />
            {t.csv}
          </Button>
        }
      />
      {report.isError && (
        <Banner
          tone="danger"
          role="alert"
          title={ui.errorTitle}
          actions={
            <Button variant="outline" size="sm" onClick={() => report.refetch()}>
              {ui.retry}
            </Button>
          }
        >
          {report.error.message}
        </Banner>
      )}
      {d && <ReportTotals totals={d.totals} />}
      {d && d.excluded_unknown_due > 0 && (
        <Banner tone="warning" role="note" title={t.excluded(d.excluded_unknown_due)} />
      )}
      <section className="bg-surface border-border min-w-0 rounded-md border">
        <ReportFilterBar filters={filters} onChange={go} />
        {report.isPending && <SkeletonTable rows={8} columns={6} />}
        {d && (
          <div aria-busy={report.isPlaceholderData} className="border-border border-t">
            <DataTable
              caption={t.caption}
              columns={columns()}
              data={d.items}
              getRowId={(r) => r.id}
              empty={
                <EmptyState icon={Wallet} title={t.emptyTitle} description={t.emptyDescription} />
              }
            />
            {(d.next_cursor || filters.cursor) && (
              <Pagination
                shown={d.items.length}
                total={d.total_count}
                cursor={filters.cursor}
                nextCursor={d.next_cursor ?? null}
                onPage={(cursor) => go({ ...filters, cursor })}
              />
            )}
          </div>
        )}
      </section>
    </div>
  );
}
