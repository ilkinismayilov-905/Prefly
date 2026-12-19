"use client";

import { formatDateLong } from "@payproof/api-client/format";
import { dashboardText, queueText as t, ui } from "@payproof/api-client/i18n";
import { useRouter, useSearchParams } from "next/navigation";
import type { ReactNode } from "react";
import { Button } from "@/components/ui/button";
import { Banner, EmptyState, PageHeader } from "@/components/ui/layout";
import { SkeletonTable } from "@/components/ui/skeleton";
import { useCan, useMe } from "@/features/auth";
import { NewPackageButton, sortFromParam, sortParam, usePackageList } from "@/features/packages";
import { Pagination } from "@/features/packages/components/pagination";
import { cn } from "@/lib/utils";
import { hasFilters, pickFilters, type DashFilters } from "../filters";
import { useDashboard } from "../queries";
import { QUEUE_VIEWS, queueQuery, queueSearch, queueState, type QueueState } from "../queue";
import { filterText } from "../texts-filters";
import { FilterBar } from "./filter-bar";
import { Filters, QueueViews } from "./queue-controls";
import { QueueTable } from "./queue-table";
import { RolePanel } from "./role-panel";

const Frame = ({ children }: { children: ReactNode }) => (
  <section className="bg-surface border-border min-w-0 rounded-md border">{children}</section>
);

/**
 * The overview is the review queue: counters per status choose the view, the table lists what
 * waits — longest waiting first for problems. View, filters, sort and page live in the URL.
 */
export function OverviewScreen() {
  const router = useRouter();
  const me = useMe().data;
  const company = me?.company.name ?? "";
  const canApprove = useCan("APPROVE_PACKAGE");
  const canEdit = useCan("EDIT_PACKAGE");
  const state = queueState(new URLSearchParams(useSearchParams().toString()), canApprove);
  const filters = pickFilters(state);
  const dashboard = useDashboard(filters); // same filters as the queue below and every link
  const list = usePackageList(queueQuery(state));
  const d = dashboard.data;
  const go = (next: QueueState) => router.push(`/overview${queueSearch(next)}`, { scroll: false });
  const setFilters = (f: DashFilters) =>
    go({ view: state.view, issue: state.issue, sort: state.sort, ...f });
  const sort = sortFromParam(state.sort ?? QUEUE_VIEWS[state.view].sort);
  const filtered = Boolean(state.issue || hasFilters(filters));

  return (
    <div className="flex flex-col gap-3">
      <PageHeader
        title={dashboardText.title}
        description={d && t.description(company, formatDateLong(d.as_of))}
        actions={<NewPackageButton />}
      />
      {dashboard.isError && (
        <Banner
          tone="danger"
          role="alert"
          title={ui.errorTitle}
          actions={
            <Button variant="outline" size="sm" onClick={() => dashboard.refetch()}>
              {ui.retry}
            </Button>
          }
        >
          {dashboard.error.message}
        </Banner>
      )}
      <FilterBar filters={filters} onChange={setFilters} />
      {d && d.package_count === 0 && hasFilters(filters) && (
        <EmptyState
          headingLevel={2}
          title={filterText.emptyTitle}
          description={filterText.emptyDescription}
          action={
            <Button variant="outline" size="sm" onClick={() => setFilters({})}>
              {ui.clearFilters}
            </Button>
          }
        />
      )}
      {d && me && !(d.package_count === 0 && hasFilters(filters)) && (
        <RolePanel
          dashboard={d}
          userId={me.id}
          role={canApprove ? "approver" : canEdit ? "operator" : "auditor"}
        />
      )}
      <Frame>
        <QueueViews state={state} counts={d?.status_counts} />
        <Filters state={state} onChange={go} />
        {list.isPending && <SkeletonTable rows={8} columns={5} />}
        {list.isError && (
          <Banner
            tone="danger"
            role="alert"
            title={ui.errorTitle}
            className="m-3"
            actions={
              <Button variant="outline" size="sm" onClick={() => list.refetch()}>
                {ui.retry}
              </Button>
            }
          >
            {list.error.message}
          </Banner>
        )}
        {list.data && (
          <div
            aria-busy={list.isPlaceholderData}
            className={cn("border-border border-t", list.isPlaceholderData && "opacity-60")}
          >
            <QueueTable
              items={list.data.items}
              asOf={d?.as_of}
              caption={t.caption(t.views[state.view])}
              sort={sort}
              onSort={(s) => go({ ...state, sort: sortParam(s), cursor: undefined })}
              empty={
                <EmptyState
                  headingLevel={2}
                  title={t.emptyTitle}
                  description={
                    filtered ? t.emptyFiltered : state.view === "open" ? t.emptyOpen : undefined
                  }
                  action={
                    filtered && (
                      <Button variant="outline" size="sm" onClick={() => go({ view: state.view })}>
                        {ui.clearFilters}
                      </Button>
                    )
                  }
                />
              }
            />
            {(list.data.next_cursor || state.cursor) && (
              <Pagination
                shown={list.data.items.length}
                total={list.data.total_count}
                cursor={state.cursor}
                nextCursor={list.data.next_cursor}
                onPage={(cursor) => go({ ...state, cursor })}
              />
            )}
          </div>
        )}
      </Frame>
    </div>
  );
}
