"use client";

import { profileText as t, registryText } from "@payproof/api-client/i18n";
import Link from "next/link";
import { useState } from "react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { ConfirmDialog } from "@/components/ui/confirm-dialog";
import { Banner, EmptyState, PageHeader } from "@/components/ui/layout";
import { QueryError } from "@/components/ui/query-error";
import { Loading, SkeletonBar } from "@/components/ui/skeleton";
import { useCan } from "@/features/auth";
import { CustomerReceivables } from "@/features/receivables/report";
import { useArchiveCustomer, useCustomerProfile } from "../queries";
import { CustomerForm } from "./customer-form";
import { ContractsSection } from "./customer-contracts";
import { CustomerHistory, NotConnectedSection, RelatedPackages } from "./customer-sections";

const FIELDS = [
  "external_id",
  "voen",
  "contact_name",
  "contact_phone",
  "finance_email",
  "payment_term_days",
] as const;

/** One customer: profile, related packages, rules, history; archive and restore for MANAGE_CUSTOMERS. */
export function CustomerProfileScreen({ id }: { id: string }) {
  const customer = useCustomerProfile(id);
  const archive = useArchiveCustomer(id);
  const canManage = useCan("MANAGE_CUSTOMERS");
  const [editing, setEditing] = useState(false);
  const [confirming, setConfirming] = useState(false);

  if (customer.isPending)
    return (
      <Loading className="grid gap-4">
        <SkeletonBar className="h-10 w-1/3" />
        <SkeletonBar className="h-48 w-full rounded-md" />
      </Loading>
    );
  if (customer.isError) return <QueryError error={customer.error} onRetry={customer.refetch} />;
  const c = customer.data;
  if (!c) return <EmptyState title={t.notFound} />;
  const archived = c.archived_at !== null && c.archived_at !== undefined;

  const run = (action: "archive" | "restore") =>
    archive.mutateAsync(action).then(() => {
      toast.success(action === "archive" ? t.archived : t.restored);
    });

  return (
    <>
      <p className="mb-2 text-sm">
        <Link
          href="/customers"
          className="text-text-2 hover:text-text underline-offset-2 hover:underline"
        >
          {`← ${t.back}`}
        </Link>
      </p>
      <PageHeader
        title={c.name}
        actions={
          <div className="flex flex-wrap gap-2">
            {!archived && (
              <Button
                variant="outline"
                disabled={!canManage}
                title={canManage ? undefined : t.noPermission}
                onClick={() => setEditing(true)}
              >
                {t.edit}
              </Button>
            )}
            <Button
              variant={archived ? "default" : "outline"}
              disabled={!canManage || archive.isPending}
              title={canManage ? undefined : t.noPermission}
              onClick={() => (archived ? void run("restore").catch(() => {}) : setConfirming(true))}
            >
              {archived ? t.restore : t.archive}
            </Button>
          </div>
        }
      />
      {archived && (
        <Banner tone="neutral" title={registryText.archived} className="mb-4">
          {t.archivedBanner}
        </Banner>
      )}
      <div className="grid gap-4 @3xl:grid-cols-2">
        <section className="bg-surface border-border shadow-1 rounded-lg border p-4">
          <h2 className="mb-3 text-sm font-semibold">{t.sections.profile}</h2>
          <dl className="grid gap-2 text-sm">
            {FIELDS.map((f) => (
              <div key={f} className="flex justify-between gap-4">
                <dt className="text-text-2">{t.fields[f]}</dt>
                <dd className="min-w-0 text-right break-words">{c[f] ?? "—"}</dd>
              </div>
            ))}
          </dl>
        </section>
        <section className="bg-surface border-border shadow-1 rounded-lg border p-4">
          <h2 className="mb-3 text-sm font-semibold">{t.sections.rules}</h2>
          <p className="text-text-2 mb-2 text-sm">
            {c.current_requirements
              ? registryText.rulesVersion(c.current_requirements.version)
              : t.rulesNone}
          </p>
          <Link href="/rules" className="text-brand text-sm underline-offset-2 hover:underline">
            {t.rulesOpen}
          </Link>
        </section>
        <RelatedPackages customerId={c.id} />
        <CustomerHistory customerId={c.id} />
        <NotConnectedSection title={t.sections.issues} body={t.issuesNotConnected} />
        <ContractsSection customerId={c.id} />
        <CustomerReceivables customerId={c.id} />
        <NotConnectedSection title={t.sections.accounting} body={t.accountingNotConnected} />
      </div>
      <CustomerForm customer={c} open={editing} onOpenChange={setEditing} />
      <ConfirmDialog
        open={confirming}
        onOpenChange={setConfirming}
        title={t.archiveTitle}
        description={t.archiveBody}
        confirmLabel={t.archive}
        onConfirm={() => run("archive")}
      />
    </>
  );
}
