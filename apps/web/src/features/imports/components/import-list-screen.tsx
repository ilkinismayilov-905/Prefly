"use client";

import type { Schemas } from "@payproof/api-client";
import { formatDateTime } from "@payproof/api-client/format";
import { ui } from "@payproof/api-client/i18n";
import { useQuery } from "@tanstack/react-query";
import type { ColumnDef } from "@tanstack/react-table";
import { FileUp } from "lucide-react";
import Link from "next/link";
import { DateTime } from "@/components/format";
import { Button } from "@/components/ui/button";
import { DataTable } from "@/components/ui/data-table";
import { Banner, EmptyState, PageHeader } from "@/components/ui/layout";
import { SkeletonTable } from "@/components/ui/skeleton";
import { fetchImportBatches, importKeys } from "../queries";
import { listText as t } from "../texts-list";

type Summary = Schemas["ImportBatchSummary"];

const columns = (): ColumnDef<Summary>[] => [
  {
    id: "created",
    header: t.col.created,
    cell: ({ row }) => (
      <span className="text-sm whitespace-nowrap tabular-nums">
        <DateTime value={row.original.created_at} format="datetime" />
      </span>
    ),
  },
  { id: "state", header: t.col.state, cell: ({ row }) => t.state[row.original.state] },
  {
    id: "files",
    header: t.col.files,
    cell: ({ row: { original: b } }) => {
      const p = b.progress;
      return (
        <span className="text-sm">
          {t.files(p.done, p.total, p.failed + p.duplicate + p.needs_review + p.cancelled)}
        </span>
      );
    },
  },
  {
    id: "open",
    header: () => <span className="sr-only">{t.col.open}</span>,
    cell: ({ row: { original: b } }) => (
      <Link
        href={`/imports/${b.id}`}
        className="text-brand text-sm underline-offset-2 hover:underline"
      >
        {t.open}
        <span className="sr-only"> ({formatDateTime(b.created_at)})</span>
      </Link>
    ),
  },
];

/** The company's imports, newest first (server order). */
export function ImportListScreen() {
  const list = useQuery({
    queryKey: importKeys.list(),
    queryFn: ({ signal }) => fetchImportBatches(signal),
  });
  return (
    <>
      <PageHeader title={t.title} description={t.description} />
      {list.isPending && <SkeletonTable rows={6} columns={4} />}
      {list.isError && (
        <Banner
          tone="danger"
          role="alert"
          title={ui.errorTitle}
          actions={
            <Button variant="outline" onClick={() => list.refetch()}>
              {ui.retry}
            </Button>
          }
        >
          {list.error.message}
        </Banner>
      )}
      {list.data && (
        <div className="bg-surface border-border min-w-0 rounded-lg border">
          <DataTable
            caption={t.caption}
            columns={columns()}
            data={list.data.items}
            getRowId={(b) => b.id}
            empty={
              <EmptyState icon={FileUp} title={t.emptyTitle} description={t.emptyDescription} />
            }
          />
        </div>
      )}
    </>
  );
}
