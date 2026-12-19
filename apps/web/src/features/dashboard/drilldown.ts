import { listSearch, type ListParams } from "@/features/packages/url";
import type { DashFilters } from "./filters";

/**
 * Registry link of a dashboard figure. It carries the dashboard's own filters plus what defines
 * the figure (status, rule), written with the registry's `listSearch` — so the number shown and the
 * list the link opens are selected by the very same parameters.
 */
export const registryHref = (filters: DashFilters, figure: ListParams = {}) =>
  `/packages${listSearch({ ...filters, ...figure })}`;

/** What "blocked" means on the dashboard: the packages that need a fix or a review. */
export const BLOCKED_STATUSES: NonNullable<ListParams["status"]> = ["NEEDS_FIX", "NEEDS_REVIEW"];
