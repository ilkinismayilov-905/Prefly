"use client";

import type { Schemas } from "@payproof/api-client";
import { registryText } from "@payproof/api-client/i18n";
import type { ColumnDef } from "@tanstack/react-table";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useMemo, useState } from "react";
import { Button } from "@/components/ui/button";
import { DataTable } from "@/components/ui/data-table";
import { EmptyState, PageHeader } from "@/components/ui/layout";
import { QueryError } from "@/components/ui/query-error";
import { SearchBox } from "@/components/ui/search-box";
import { SkeletonTable } from "@/components/ui/skeleton";
import { useCan } from "@/features/auth";
import { cn } from "@/lib/utils";
import { useCustomerRegistry } from "../queries";
import { CustomerForm } from "./customer-form";

type Customer = Schemas["Customer"];
const DASH = "—";

const columns = (): ColumnDef<Customer>[] => [
  {
    id: "name",
    header: registryText.columns.name,
    cell: ({ row: { original: c } }) => (
      <span className="flex flex-wrap items-center gap-2">
        <Link
          href={`/customers/${c.id}`}
          aria-label={registryText.open(c.name)}
          className="font-semibold hover:underline pointer-coarse:inline-flex pointer-coarse:min-h-11 pointer-coarse:items-center"
        >
          {c.name}
        </Link>
        {c.archived_at && (
          <span className="border-border bg-surface-2 text-text-2 rounded-sm border px-1.5 text-xs">
            {registryText.archived}
          </span>
        )}
      </span>
    ),
  },
  { id: "voen", header: registryText.columns.voen, cell: ({ row }) => row.original.voen },
  {
    id: "contact",
    header: registryText.columns.contact,
    cell: ({ row: { original: c } }) =>
      [c.contact_name, c.finance_email].filter(Boolean).join(" · ") || registryText.noContact,
  },
  {
    id: "term",
    header: registryText.columns.term,
    cell: ({ row: { original: c } }) =>
      c.payment_term_days == null ? DASH : registryText.paymentTerm(c.payment_term_days),
  },
  {
    id: "rules",
    header: registryText.columns.rules,
    cell: ({ row: { original: c } }) =>
      c.current_requirements
        ? registryText.rulesVersion(c.current_requirements.version)
        : registryText.noRules,
  },
];

/** Customer registry: search (`q`) and the archived toggle (`archived=1`) live in the URL. */
export function CustomerRegistry() {
  const router = useRouter();
  const sp = useSearchParams();
  const q = (sp.get("q") ?? "").trim();
  const archived = sp.get("archived") === "1";
  const list = useCustomerRegistry(q, archived);
  const canManage = useCan("MANAGE_CUSTOMERS");
  const [adding, setAdding] = useState(false);
  const cols = useMemo(() => columns(), []);

  const go = (next: { q?: string; archived?: boolean }, mode: "push" | "replace") => {
    const params = new URLSearchParams();
    if (next.q) params.set("q", next.q);
    if (next.archived) params.set("archived", "1");
    const s = params.toString();
    router[mode](s ? `/customers?${s}` : "/customers", { scroll: false });
  };

  return (
    <>
      <CustomerForm
        open={adding}
        onOpenChange={setAdding}
        onSaved={(c) => router.push(`/customers/${c.id}`)}
      />
      <PageHeader
        title={registryText.title}
        description={registryText.description}
        actions={
          <Button
            disabled={!canManage}
            title={canManage ? undefined : registryText.noPermission}
            onClick={() => setAdding(true)}
          >
            {registryText.add}
          </Button>
        }
      />
      <section className="bg-surface border-border shadow-1 min-w-0 rounded-lg border">
        <div className="border-border flex flex-wrap items-center gap-3 border-b p-3">
          <SearchBox
            label={registryText.searchLabel}
            placeholder={registryText.searchPlaceholder}
            value={q}
            onSearch={(v) => go({ q: v, archived }, "replace")}
            className="min-w-[220px] flex-1"
          />
          <label className="text-text-2 flex items-center gap-2 text-sm">
            <input
              type="checkbox"
              checked={archived}
              onChange={(e) => go({ q, archived: e.target.checked }, "push")}
              className="accent-brand size-4 pointer-coarse:size-6"
            />
            {registryText.showArchived}
          </label>
        </div>
        {list.isPending && <SkeletonTable rows={6} columns={5} />}
        {list.isError && <QueryError error={list.error} onRetry={() => list.refetch()} />}
        {list.data && (
          <div
            aria-busy={list.isPlaceholderData}
            className={cn(list.isPlaceholderData && "opacity-60")}
          >
            <p className="text-text-2 px-3 py-2 text-sm">{registryText.count(list.data.length)}</p>
            <DataTable
              caption={registryText.title}
              columns={cols}
              data={list.data}
              getRowId={(c) => c.id}
              empty={
                <EmptyState title={registryText.emptyTitle} description={registryText.emptyBody} />
              }
            />
          </div>
        )}
      </section>
    </>
  );
}
