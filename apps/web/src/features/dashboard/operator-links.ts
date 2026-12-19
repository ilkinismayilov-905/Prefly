import { registryHref } from "./drilldown";
import type { DashFilters } from "./filters";

/**
 * Registry links of the operator view. They use the registry's own query keys (`listSearch`), so
 * the link and the filtered list stay one contract; the overview's period and customer carry over
 * (the owner is always the operator). The contract has no overdue or upload-time filter: "recent"
 * is the packages still being processed or reviewed, overdue is the task list.
 */
export function operatorLinks(userId: string, filters: DashFilters = {}) {
  const mine = { ...filters, owner_id: userId };
  return {
    mine: registryHref(mine),
    fix: registryHref(mine, { status: ["NEEDS_FIX"], sort: "-problem_age" }),
    recent: registryHref(mine, { status: ["PROCESSING", "NEEDS_REVIEW"] }),
    overdue: `/tasks?assignee=${userId}`,
  };
}
