import type { Schemas } from "@payproof/api-client";
import { listParams, type ListParams } from "@/features/packages/url";
import { dashFilters, pickFilters, type DashFilters } from "./filters";

type Status = Schemas["PackageStatus"];
type Counts = Schemas["Dashboard"]["status_counts"];

/** Queue views of the overview: each is a fixed status filter with the order that suits it. */
export const QUEUE_VIEWS = {
  open: { status: ["NEEDS_FIX", "NEEDS_REVIEW"], sort: "-problem_age" },
  fix: { status: ["NEEDS_FIX"], sort: "-problem_age" },
  review: { status: ["NEEDS_REVIEW"], sort: "-problem_age" },
  approval: { status: ["READY_FOR_APPROVAL"], sort: "-updated_at" },
  export: { status: ["APPROVED_READY"], sort: "-updated_at" },
  processing: { status: ["PROCESSING"], sort: "-updated_at" },
} as const satisfies Record<string, { status: Status[]; sort: NonNullable<ListParams["sort"]> }>;

export type QueueView = keyof typeof QUEUE_VIEWS;
export const QUEUE_PAGE_SIZE = 25;

const isView = (v: string | null): v is QueueView => !!v && Object.hasOwn(QUEUE_VIEWS, v);

/** Views where a rule ("issue") filter means something: only problem states have blockers. */
export const hasProblems = (view: QueueView) =>
  view === "open" || view === "fix" || view === "review";

/** How many packages a view holds (integers from the dashboard, never money). */
export const viewCount = (view: QueueView, counts: Counts) =>
  QUEUE_VIEWS[view].status.reduce((n, s) => n + counts[s], 0);

export interface QueueState extends DashFilters {
  view: QueueView;
  issue?: string;
  sort?: NonNullable<ListParams["sort"]>;
  cursor?: string;
}

/**
 * URL → queue state. Untrusted input: unknown views fall back to the default, and the filters go
 * through the package list's own validation. The approver starts on what awaits their decision.
 */
export function queueState(sp: URLSearchParams, canApprove: boolean): QueueState {
  const raw = sp.get("view");
  const view: QueueView = isView(raw) ? raw : canApprove ? "approval" : "open";
  const { issue, sort, cursor } = listParams(sp);
  return {
    view,
    ...dashFilters(sp),
    ...(issue && hasProblems(view) && { issue }),
    ...(sort && { sort }),
    ...(cursor && { cursor }),
  };
}

/** Queue state → canonical `?…` (the view is always written, so a shared link is unambiguous). */
export function queueSearch(state: QueueState): string {
  const sp = new URLSearchParams({ view: state.view });
  for (const key of ["customer_id", "owner_id", "from", "to", "issue", "sort", "cursor"] as const) {
    const v = state[key];
    if (v) sp.set(key, v);
  }
  return `?${sp.toString()}`;
}

/** Queue state → the `GET /v1/packages` query. */
export function queueQuery(state: QueueState): ListParams {
  const { status, sort } = QUEUE_VIEWS[state.view];
  return {
    status: [...status],
    sort: state.sort ?? sort,
    limit: QUEUE_PAGE_SIZE,
    ...pickFilters(state),
    ...(state.issue && { issue: state.issue }),
    ...(state.cursor && { cursor: state.cursor }),
  };
}

/** The same filters on the full package list, where every other filter is available. */
export function fullListHref(state: QueueState): string {
  const sp = new URLSearchParams({ status: QUEUE_VIEWS[state.view].status.join(",") });
  for (const [key, v] of Object.entries(pickFilters(state))) sp.set(key, v);
  if (state.issue) sp.set("issue", state.issue);
  return `/packages?${sp.toString().replaceAll("%2C", ",")}`;
}
