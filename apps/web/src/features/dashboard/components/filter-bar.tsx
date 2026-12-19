"use client";

import { packagesText } from "@payproof/api-client/i18n";
import { X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { useCustomers } from "@/features/customers";
import { useAssignableUsers } from "@/features/users";
import { hasFilters, pickFilters, type DashFilters } from "../filters";
import { filterText as t } from "../texts-filters";

const f = packagesText.filters;
const control =
  "border-border bg-surface focus-visible:ring-ring h-8 min-w-0 rounded-md border px-2 text-sm outline-none focus-visible:ring-2 pointer-coarse:h-11 max-sm:flex-1";

/** Date range, customer and owner of the whole overview; the values live in the URL query. */
export function FilterBar({
  filters,
  onChange,
}: {
  filters: DashFilters;
  onChange: (next: DashFilters) => void;
}) {
  const customers = useCustomers().data ?? [];
  const owners = useAssignableUsers().data ?? [];
  const set = (patch: DashFilters) => onChange(pickFilters({ ...filters, ...patch }));
  return (
    <div
      role="group"
      aria-label={t.label}
      className="bg-surface border-border flex flex-wrap items-center gap-2 rounded-md border px-3 py-2"
    >
      <label className="text-text-2 flex items-center gap-1.5 text-sm">
        {f.from}
        <input
          type="date"
          value={filters.from ?? ""}
          max={filters.to}
          onChange={(e) => set({ from: e.target.value || undefined })}
          className={control}
        />
      </label>
      <label className="text-text-2 flex items-center gap-1.5 text-sm">
        {f.to}
        <input
          type="date"
          value={filters.to ?? ""}
          min={filters.from}
          onChange={(e) => set({ to: e.target.value || undefined })}
          className={control}
        />
      </label>
      <select
        aria-label={f.customer}
        value={filters.customer_id ?? ""}
        onChange={(e) => set({ customer_id: e.target.value || undefined })}
        className={control}
      >
        <option value="">{f.customerAll}</option>
        {customers.map((c) => (
          <option key={c.id} value={c.id}>
            {c.name}
          </option>
        ))}
      </select>
      <select
        aria-label={f.owner}
        value={filters.owner_id ?? ""}
        onChange={(e) => set({ owner_id: e.target.value || undefined })}
        className={control}
      >
        <option value="">{f.ownerAll}</option>
        {owners.map((u) => (
          <option key={u.id} value={u.id}>
            {u.full_name}
          </option>
        ))}
      </select>
      {hasFilters(filters) && (
        <Button variant="ghost" size="sm" onClick={() => onChange({})}>
          <X aria-hidden />
          {f.clear}
        </Button>
      )}
      <p className="text-text-3 w-full text-xs">{t.hint}</p>
    </div>
  );
}
