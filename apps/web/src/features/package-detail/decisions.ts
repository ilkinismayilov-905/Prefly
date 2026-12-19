import { unwrap, type ApiError, type Schemas } from "@payproof/api-client";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { dashboardKeys } from "@/features/dashboard";
import { packageKeys } from "@/features/packages";
import { taskKeys } from "@/features/tasks";
import { api } from "@/lib/api";
import { packageMutationKey } from "./mutations";

type Decision = Schemas["PackageDecision"];
const path = (id: string) => ({ path: { package_id: id } });

/** Bound to the version and rule set the approver looked at (the server answers 409 otherwise). */
export interface Bound {
  expected_version: number;
  expected_requirement_set_version: number;
}

/** Append-only decision journal of the package (every version, oldest first). */
export const decisionsKey = (id: string) => [...packageKeys.all, "decisions", id] as const;
export const useDecisions = (id: string) =>
  useQuery({
    queryKey: decisionsKey(id),
    queryFn: ({ signal }) =>
      unwrap(api.GET("/v1/packages/{package_id}/decisions", { params: path(id), signal })),
    select: (data) => data.items,
  });

/**
 * A decision answers with its journal entry, not the package: refetch the package and everything
 * listing it. 409 VERSION_CONFLICT and the 403 separation-of-duties answer are explained by the
 * dialog (inline), not by a toast.
 */
function useDecisionMutation<V>(id: string, request: (vars: V) => Promise<Decision>) {
  const client = useQueryClient();
  return useMutation<Decision, ApiError, V>({
    mutationKey: packageMutationKey(id),
    mutationFn: request,
    meta: { inlineErrors: ["VERSION_CONFLICT", "FORBIDDEN"] },
    onSettled: () =>
      Promise.all([
        client.invalidateQueries({ queryKey: packageKeys.all }),
        client.invalidateQueries({ queryKey: dashboardKeys.all }),
        client.invalidateQueries({ queryKey: taskKeys.all }),
      ]),
  });
}

/** Back to the operator with a reason, a responsible member, the required work and a due date. */
export const useReturnForRevision = (id: string) =>
  useDecisionMutation(
    id,
    (
      body: Bound & {
        reason: string;
        responsible_user_id: string;
        required_work: string;
        due_date: string;
      },
    ) =>
      unwrap(api.POST("/v1/packages/{package_id}/return-for-revision", { params: path(id), body })),
  );

/** This version is neither approved nor exported; the reason is journaled. */
export const useRejectPackage = (id: string) =>
  useDecisionMutation(id, (body: Bound & { reason: string }) =>
    unwrap(api.POST("/v1/packages/{package_id}/reject", { params: path(id), body })),
  );

/** The operator hands a returned package back after the revision. */
export const useResubmit = (id: string) => {
  const client = useQueryClient();
  return useMutation<Decision, ApiError, { expected_version: number }>({
    mutationKey: packageMutationKey(id),
    mutationFn: (body) =>
      unwrap(api.POST("/v1/packages/{package_id}/resubmit", { params: path(id), body })),
    onSettled: () => client.invalidateQueries({ queryKey: packageKeys.all }),
  });
};
