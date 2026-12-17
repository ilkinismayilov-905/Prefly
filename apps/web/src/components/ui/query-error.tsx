import { ApiError } from "@payproof/api-client";
import { StatePage, type StateKind } from "@/components/ui/states";

/** Which state page tells the user what happened; anything unrecognised is the generic error. */
export function stateKindFor(error: unknown): StateKind {
  if (!(error instanceof ApiError)) return "error";
  if (error.code === "NETWORK_ERROR") return "offline";
  if (error.status === 403) return "forbidden";
  if (error.status === 404) return "notFound";
  if (error.status === 409) return "conflict";
  if (error.status === 429) return "rateLimited";
  return "error";
}

/** A failed query as a state page; "try again" refetches (hidden for 403/404, where it cannot help). */
export function QueryError({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  const kind = stateKindFor(error);
  const retryable = kind !== "forbidden" && kind !== "notFound";
  return (
    <StatePage
      kind={kind}
      onRetry={retryable ? onRetry : undefined}
      code={error instanceof ApiError ? error.code : undefined}
    />
  );
}
