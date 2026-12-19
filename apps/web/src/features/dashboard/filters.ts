import { listParams, type ListParams } from "@/features/packages/url";

/**
 * The overview's filter bar: period (invoice date), customer and owner. These four are the part of
 * the registry's filters that the dashboard also takes (contract 0.15.0), so one object feeds the
 * dashboard query, the queue and every drilldown link.
 */
export type DashFilters = Pick<ListParams, "customer_id" | "owner_id" | "from" | "to">;

const KEYS = ["customer_id", "owner_id", "from", "to"] as const;

/** Any object that carries the filters (URL state, queue state) → just the filters, unset keys omitted. */
export function pickFilters(source: DashFilters): DashFilters {
  const out: DashFilters = {};
  for (const key of KEYS) {
    const v = source[key];
    if (v) out[key] = v;
  }
  return out;
}

/** URL → filters. Untrusted input: values go through the registry's own validation. */
export const dashFilters = (sp: URLSearchParams): DashFilters => pickFilters(listParams(sp));

export const hasFilters = (f: DashFilters) => KEYS.some((k) => Boolean(f[k]));
