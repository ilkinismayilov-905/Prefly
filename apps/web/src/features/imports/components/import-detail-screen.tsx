"use client";

import { ui } from "@payproof/api-client/i18n";
import { PackageX } from "lucide-react";
import Link from "next/link";
import { Button } from "@/components/ui/button";
import { Banner, EmptyState, PageHeader } from "@/components/ui/layout";
import { SkeletonTable } from "@/components/ui/skeleton";
import { useImportBatch } from "../use-import-batch";
import { screenText as t } from "../texts-screen";
import { BatchActions } from "./batch-actions";
import { BatchView } from "./batch-view";

/** One import batch, restored from the server by id; refreshes itself until nothing is open. */
export function ImportDetailScreen({ id }: { id: string }) {
  const batch = useImportBatch(id);
  const data = batch.data;
  const open = data ? data.batch.progress.queued + data.batch.progress.processing : 0;

  return (
    <>
      <PageHeader
        title={t.title}
        description={t.description}
        actions={
          <Button asChild variant="outline" size="lg">
            <Link href="/imports">{t.allImports}</Link>
          </Button>
        }
      />
      {batch.isPending && <SkeletonTable rows={6} columns={4} />}
      {batch.isError &&
        (batch.error.status === 404 ? (
          <EmptyState icon={PackageX} title={t.notFoundTitle} description={t.notFoundBody} />
        ) : (
          <Banner
            tone="danger"
            role="alert"
            title={ui.errorTitle}
            actions={
              <Button variant="outline" onClick={() => batch.refetch()}>
                {ui.retry}
              </Button>
            }
          >
            {batch.error.message}
          </Banner>
        ))}
      {data && (
        <div className="space-y-4">
          {/* polite: the count changes while a worker runs, and is read once when it settles */}
          <p role="status" aria-live="polite" className="text-text-2 text-sm">
            {open ? t.live.running(open) : t.live.settled}
          </p>
          <BatchActions batch={data.batch} />
          <BatchView data={data} />
        </div>
      )}
    </>
  );
}
