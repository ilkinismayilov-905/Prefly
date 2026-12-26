import type { paths, Schemas } from "@payproof/api-client";

export type ReportQuery = NonNullable<paths["/v1/receivables"]["get"]["parameters"]["query"]>;
export interface ReportFilters {
  customer_id?: string;
  currency?: Schemas["Currency"];
  from?: string;
  to?: string;
  cursor?: string;
}

const PAGE = 25;
const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
const CURRENCIES: readonly string[] = ["AZN", "USD"];
const isDate = (v: string) => {
  const t = Date.parse(`${v}T00:00:00Z`);
  return (
    /^\d{4}-\d{2}-\d{2}$/.test(v) && !Number.isNaN(t) && new Date(t).toISOString().startsWith(v)
  );
};

/** URL → filters, keeping only values the API accepts (a shared link is untrusted input). */
export function reportFilters(sp: URLSearchParams): ReportFilters {
  const customer = sp.get("customer_id") ?? "";
  const currency = sp.get("currency") ?? "";
  const from = sp.get("from") ?? "";
  const to = sp.get("to") ?? "";
  const cursor = sp.get("cursor") ?? "";
  return {
    ...(UUID.test(customer) && { customer_id: customer }),
    ...(CURRENCIES.includes(currency) && { currency: currency as Schemas["Currency"] }),
    ...(isDate(from) && { from }),
    ...(isDate(to) && (!isDate(from) || to >= from) && { to }),
    ...(cursor && { cursor }),
  };
}

/** Filters → canonical `?…` (or ""). */
export function reportSearch(f: ReportFilters): string {
  const sp = new URLSearchParams();
  for (const key of ["customer_id", "currency", "from", "to", "cursor"] as const) {
    if (f[key]) sp.set(key, f[key]);
  }
  const s = sp.toString();
  return s ? `?${s}` : "";
}

/** Filters → `GET /v1/receivables`; the CSV is every filtered row, so it has no paging. */
export function reportQuery(f: ReportFilters, opts: { csv?: boolean } = {}): ReportQuery {
  const { cursor, ...scope } = f;
  return opts.csv
    ? { ...scope, format: "csv" }
    : { ...scope, ...(cursor && { cursor }), limit: PAGE };
}
