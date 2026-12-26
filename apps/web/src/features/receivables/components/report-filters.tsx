"use client";

import { X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { useCustomers } from "@/features/customers";
import { reportText as t } from "../report-texts";
import type { ReportFilters } from "../report-url";

const field =
  "border-border bg-surface focus-visible:ring-ring h-8 min-w-0 rounded-md border px-2 text-sm outline-none focus-visible:ring-2 pointer-coarse:h-11 max-sm:flex-1";

export function ReportFilterBar({
  filters,
  onChange,
}: {
  filters: ReportFilters;
  onChange: (next: ReportFilters) => void;
}) {
  const customers = useCustomers().data ?? [];
  const set = (patch: Partial<ReportFilters>) =>
    onChange({ ...filters, ...patch, cursor: undefined });
  const active = Boolean(filters.customer_id || filters.currency || filters.from || filters.to);
  return (
    <div className="flex flex-wrap items-center gap-2 px-3 py-2">
      <select
        aria-label={t.filters.customer}
        value={filters.customer_id ?? ""}
        onChange={(e) => set({ customer_id: e.target.value || undefined })}
        className={field}
      >
        <option value="">{t.filters.customerAll}</option>
        {customers.map((c) => (
          <option key={c.id} value={c.id}>
            {c.name}
          </option>
        ))}
      </select>
      <select
        aria-label={t.filters.currency}
        value={filters.currency ?? ""}
        onChange={(e) =>
          set({ currency: (e.target.value || undefined) as ReportFilters["currency"] })
        }
        className={field}
      >
        <option value="">{t.filters.currencyAll}</option>
        <option value="AZN">AZN</option>
        <option value="USD">USD</option>
      </select>
      {(["from", "to"] as const).map((key) => (
        <input
          key={key}
          type="date"
          aria-label={t.filters[key]}
          value={filters[key] ?? ""}
          min={key === "to" ? filters.from : undefined}
          max={key === "from" ? filters.to : undefined}
          onChange={(e) => set({ [key]: e.target.value || undefined })}
          className={field}
        />
      ))}
      {active && (
        <Button variant="ghost" size="sm" onClick={() => onChange({})}>
          <X aria-hidden />
          {t.filters.clear}
        </Button>
      )}
    </div>
  );
}
