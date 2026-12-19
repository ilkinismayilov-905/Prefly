import { listSearch } from "@/features/packages/url";

/**
 * Registry links of the operator view. They use the registry's own query keys (`listSearch`), so
 * the link and the filtered list stay one contract. The contract has no overdue or upload-time
 * filter: "recent" is the packages still being processed or reviewed, overdue is the task list.
 */
export function operatorLinks(userId: string) {
  return {
    mine: `/packages${listSearch({ owner_id: userId })}`,
    fix: `/packages${listSearch({ owner_id: userId, status: ["NEEDS_FIX"], sort: "-problem_age" })}`,
    recent: `/packages${listSearch({ owner_id: userId, status: ["PROCESSING", "NEEDS_REVIEW"] })}`,
    overdue: `/tasks?assignee=${userId}`,
  };
}
