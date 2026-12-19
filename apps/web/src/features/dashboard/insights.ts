import type { Schemas } from "@payproof/api-client";
import { listSearch, type ListParams } from "@/features/packages/url";
import { scopeOf, type QueueState } from "./queue";

export type InsightScope = ReturnType<typeof scopeOf>;
type Scope = InsightScope;
type Metrics = Schemas["DashboardMetrics"];

/** The dashboard takes the same filters as the package list; only the scope ones apply to counters. */
export const dashboardQuery = (state: QueueState): Scope => scopeOf(state);

/**
 * Any figure → the registry with the screen's scope plus the figure's own filters. The figure's
 * filters win (a "problem customer" row replaces the customer filter), so a link never lies.
 */
export function drilldownHref(scope: Scope, own: ListParams): string {
  const params: ListParams = { ...(own.status && { status: own.status }) };
  const merged = { ...scope, ...own };
  for (const key of ["customer_id", "owner_id", "from", "to", "issue", "sort"] as const) {
    if (merged[key]) params[key] = merged[key] as never;
  }
  return `/packages${listSearch(params)}`;
}

export type InsightKind = "operator" | "approver" | "auditor";

/** Role → which summary leads. Admin sees the operator's work list; the server still decides access. */
export const insightKind = (role: Schemas["Role"] | undefined): InsightKind =>
  role === "approver" ? "approver" : role === "readonly" ? "auditor" : "operator";

/** Blocked money is only "measured" when no blocked package lacks evidence for the difference. */
export const mismatchNote = (
  blocked: Pick<Metrics["blocked"], "unmeasured_package_count" | "data_gap">,
): "measured" | "gap" =>
  blocked.data_gap || blocked.unmeasured_package_count > 0 ? "gap" : "measured";
