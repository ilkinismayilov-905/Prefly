import { unwrap, type ApiError, type Schemas } from "@payproof/api-client";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { packageKeys } from "@/features/packages";
import { api } from "@/lib/api";

const duplicateKey = (id: string) => [...packageKeys.detail(id), "duplicates"] as const;

/** Other live packages of the same customer that look like this one (VIEW). */
export const useDuplicates = (id: string) =>
  useQuery({
    queryKey: duplicateKey(id),
    queryFn: ({ signal }) =>
      unwrap(
        api.GET("/v1/packages/{package_id}/duplicates", {
          params: { path: { package_id: id } },
          signal,
        }),
      ),
  });

/** Dismisses a soft similarity with a reason (EDIT_PACKAGE); a hard match is refused by the server. */
export function useDismissDuplicates(id: string) {
  const client = useQueryClient();
  return useMutation<Schemas["DuplicateReview"], ApiError, { reason: string }>({
    mutationFn: ({ reason }) =>
      unwrap(
        api.POST("/v1/packages/{package_id}/duplicates/dismiss", {
          params: { path: { package_id: id } },
          body: { reason },
        }),
      ),
    onSuccess: (review) => {
      client.setQueryData(duplicateKey(id), review);
      void client.invalidateQueries({ queryKey: packageKeys.audit(id) });
    },
  });
}

/** `error.details.matches` of a failed create/upload job; anything else is no match list. */
export function matchesOf(details: unknown): Schemas["DuplicateMatch"][] {
  const list = (details as { matches?: unknown } | null | undefined)?.matches;
  return Array.isArray(list) ? (list as Schemas["DuplicateMatch"][]) : [];
}
