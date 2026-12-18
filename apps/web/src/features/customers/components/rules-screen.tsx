"use client";

import type { Schemas } from "@payproof/api-client";
import { customersText as t, ui } from "@payproof/api-client/i18n";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Button } from "@/components/ui/button";
import { Banner, EmptyState, PageHeader } from "@/components/ui/layout";
import { Loading, SkeletonBar } from "@/components/ui/skeleton";
import { useCan } from "@/features/auth";
import { cn } from "@/lib/utils";
import { useCustomers } from "../queries";
import { RulesEditor } from "./rules-editor";

/** A customer that has an approved rule set; the editor starts from it (W-34 handles those without one). */
export type RuledCustomer = Schemas["Customer"] & {
  current_requirements: Schemas["RequirementSet"];
};

/** "PO · Təhvil · İmza · ±0,05": a customer's rules at a glance, in words. */
function summary(r: Schemas["RequirementSet"]) {
  const parts = [
    r.require_po && t.summaryPo,
    r.require_delivery && t.summaryDelivery,
    r.require_signature && t.summarySignature,
  ].filter(Boolean);
  return `${parts.length ? parts.join(" · ") : t.summaryNone} · ${t.summaryTolerance(r.tolerance.replace(".", ","))}`;
}

function CustomerList({ customers, current }: { customers: RuledCustomer[]; current: string }) {
  return (
    <nav aria-label={t.customers} className="@3xl:sticky @3xl:top-0">
      <h2 className="text-text-3 mb-1 px-2 text-xs font-semibold">{t.customers}</h2>
      <ul className="flex gap-1 overflow-x-auto pb-1 @3xl:flex-col @3xl:overflow-visible">
        {customers.map((c) => (
          <li key={c.id} className="shrink-0">
            <Link
              href={`/rules?customer=${c.id}`}
              scroll={false}
              aria-current={c.id === current ? "page" : undefined}
              className={cn(
                "hover:bg-surface-2 focus-visible:ring-ring flex flex-col rounded-md border border-transparent px-2 py-1.5 outline-none focus-visible:ring-2",
                "aria-[current=page]:border-border aria-[current=page]:bg-surface",
              )}
            >
              <span className="text-sm font-medium">{c.name}</span>
              <span className="text-text-3 text-xs tabular-nums">
                {`v${c.current_requirements.version} · ${summary(c.current_requirements)}`}
              </span>
            </Link>
          </li>
        ))}
      </ul>
    </nav>
  );
}

export function RulesScreen() {
  const customers = useCustomers();
  const canSave = useCan("MANAGE_REQUIREMENTS");
  const wanted = useSearchParams().get("customer");
  const list = (customers.data ?? []).filter((c): c is RuledCustomer => !!c.current_requirements);
  const selected = list.find((c) => c.id === wanted) ?? list[0];
  return (
    <>
      <PageHeader title={t.title} description={t.description} />
      {customers.isPending && (
        <Loading className="grid gap-4 @3xl:grid-cols-[240px_minmax(0,1fr)]">
          <SkeletonBar className="h-40 w-full rounded-md" />
          <SkeletonBar className="h-96 w-full rounded-md" />
        </Loading>
      )}
      {customers.isError && (
        <Banner
          tone="danger"
          role="alert"
          title={ui.errorTitle}
          actions={
            <Button variant="outline" onClick={() => customers.refetch()}>
              {ui.retry}
            </Button>
          }
        >
          {customers.error.message}
        </Banner>
      )}
      {customers.data && !selected && <EmptyState title={t.noCustomers} />}
      {selected && (
        <div className="@container">
          <div className="grid items-start gap-4 @3xl:grid-cols-[240px_minmax(0,1fr)]">
            <CustomerList customers={list} current={selected.id} />
            {/* a new version re-mounts the card: the form starts from the saved rules */}
            <RulesEditor
              key={`${selected.id}:${selected.current_requirements.version}`}
              customer={selected}
              canSave={canSave}
            />
          </div>
        </div>
      )}
    </>
  );
}
