"use client";

import { insightText, packagesText, queueText as t, ruleShort } from "@payproof/api-client/i18n";
import { ListFilter, X } from "lucide-react";
import Link from "next/link";
import { Button } from "@/components/ui/button";
import { useCustomers } from "@/features/customers";
import { useUsers } from "@/features/users";
import { cn } from "@/lib/utils";
import {
  fullListHref,
  hasFilters,
  hasProblems,
  queueSearch,
  scopeOf,
  viewCount,
  type QueueState,
  type QueueView,
} from "../queue";

const VIEW_ORDER: QueueView[] = ["open", "fix", "review", "approval", "export", "processing"];
const select =
  "border-border bg-surface focus-visible:ring-ring h-8 min-w-0 rounded-md border px-2 text-sm outline-none focus-visible:ring-2 pointer-coarse:h-11 max-sm:flex-1";

/** Status counters that are also the queue's views: each says how much waits, and opens it. */
export function QueueViews({
  state,
  counts,
}: {
  state: QueueState;
  counts?: Parameters<typeof viewCount>[1];
}) {
  const views = VIEW_ORDER; // all six always: a zero is information too
  return (
    <nav
      aria-label={t.viewsLabel}
      className="border-border -mx-px flex gap-1 overflow-x-auto border-b px-3"
    >
      {views.map((v) => {
        const current = state.view === v;
        const n = counts ? viewCount(v, counts) : null;
        return (
          <Link
            key={v}
            href={`/overview${queueSearch({ view: v, ...scopeOf(state) })}`}
            scroll={false}
            aria-current={current ? "page" : undefined}
            className={cn(
              "text-text-2 hover:text-text focus-visible:ring-ring -mb-px inline-flex h-10 shrink-0 items-center gap-2 border-b-2 pointer-coarse:h-11 border-transparent px-2 text-sm whitespace-nowrap outline-none focus-visible:ring-2 focus-visible:ring-inset",
              current && "border-brand text-text font-medium",
            )}
          >
            {t.views[v]}
            <span
              className={cn(
                "bg-surface-2 text-text-2 min-w-6 rounded-sm px-1.5 text-center text-xs tabular-nums",
                current && "bg-brand-50 text-brand-700",
              )}
            >
              {n ?? "–"}
            </span>
          </Link>
        );
      })}
    </nav>
  );
}

export function Filters({
  state,
  onChange,
}: {
  state: QueueState;
  onChange: (next: QueueState) => void;
}) {
  const customers = useCustomers().data ?? [];
  const users = useUsers().data ?? [];
  const filtered = hasFilters(state);
  const set = (patch: Partial<QueueState>) => {
    const next: QueueState = { ...state, ...patch, cursor: undefined };
    onChange(next);
  };
  return (
    <div className="flex flex-wrap items-center gap-2 px-3 py-2">
      <p className="text-text-3 mr-auto text-xs max-md:w-full">{t.viewHint[state.view]}</p>
      <select
        aria-label={packagesText.filters.customer}
        value={state.customer_id ?? ""}
        onChange={(e) => set({ customer_id: e.target.value || undefined })}
        className={select}
      >
        <option value="">{t.customerAll}</option>
        {customers.map((c) => (
          <option key={c.id} value={c.id}>
            {c.name}
          </option>
        ))}
      </select>
      <select
        aria-label={insightText.scope.owner}
        value={state.owner_id ?? ""}
        onChange={(e) => set({ owner_id: e.target.value || undefined })}
        className={select}
      >
        <option value="">{insightText.scope.ownerAll}</option>
        {users.map((u) => (
          <option key={u.id} value={u.id}>
            {u.full_name}
          </option>
        ))}
      </select>
      {(["from", "to"] as const).map((key) => (
        <input
          key={key}
          type="date"
          aria-label={insightText.scope[key]}
          title={insightText.scope.hint}
          value={state[key] ?? ""}
          min={key === "to" ? state.from : undefined}
          max={key === "from" ? state.to : undefined}
          onChange={(e) => set({ [key]: e.target.value || undefined })}
          className={select}
        />
      ))}
      {hasProblems(state.view) && (
        <select
          aria-label={packagesText.filters.issue}
          value={state.issue ?? ""}
          onChange={(e) => set({ issue: e.target.value || undefined })}
          className={select}
        >
          <option value="">{t.issueAll}</option>
          {Object.entries(ruleShort).map(([id, short]) => (
            <option key={id} value={id}>{`${id} · ${short}`}</option>
          ))}
        </select>
      )}
      {filtered && (
        <Button
          variant="ghost"
          size="sm"
          onClick={() => onChange({ view: state.view, sort: state.sort })}
        >
          <X aria-hidden />
          {packagesText.filters.clear}
        </Button>
      )}
      <Button asChild variant="ghost" size="sm">
        <Link href={fullListHref(state)}>
          <ListFilter aria-hidden />
          {t.allFilters}
        </Link>
      </Button>
    </div>
  );
}
