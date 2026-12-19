import { unwrap, type ApiError, type Schemas } from "@payproof/api-client";
import { commentsText as t } from "@payproof/api-client/i18n";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";

// live updates: `comment.changed` is an unknown type for the invalidation map, so everything refetches
export const commentKeys = {
  all: ["comments"] as const,
  list: (packageId: string) => [...commentKeys.all, packageId] as const,
  candidates: (packageId: string, q: string) =>
    [...commentKeys.list(packageId), "candidates", q] as const,
};

export const useComments = (packageId: string) =>
  useQuery({
    queryKey: commentKeys.list(packageId),
    queryFn: ({ signal }) =>
      unwrap(
        api.GET("/v1/packages/{package_id}/comments", {
          params: { path: { package_id: packageId } },
          signal,
        }),
      ),
    select: (list) => list.items,
  });

/** Members who may be mentioned (COMMENT); `q` matches the name. */
export const useMentionCandidates = (packageId: string, q: string, enabled: boolean) =>
  useQuery({
    queryKey: commentKeys.candidates(packageId, q),
    enabled,
    queryFn: ({ signal }) =>
      unwrap(
        api.GET("/v1/packages/{package_id}/mention-candidates", {
          params: { path: { package_id: packageId }, query: { q, limit: 8 } },
          signal,
        }),
      ),
    select: (list) => list.items,
  });

/** Validation errors are explained inside the form (`commentError`), not by the global toast. */
const meta = { inlineErrors: ["VALIDATION_ERROR"] };

function useCommentMutation<V>(
  packageId: string,
  request: (vars: V) => Promise<Schemas["Comment"]>,
) {
  const client = useQueryClient();
  return useMutation<Schemas["Comment"], ApiError, V>({
    meta,
    mutationFn: request,
    // a comment never changes the package: only the thread is refreshed
    onSettled: () => client.invalidateQueries({ queryKey: commentKeys.list(packageId) }),
  });
}

/** No `expected_version`: a comment never touches the package version (contract 0.16.0). */
export const useCreateComment = (packageId: string) =>
  useCommentMutation(packageId, (body: Schemas["CreateComment"]) =>
    unwrap(
      api.POST("/v1/packages/{package_id}/comments", {
        params: { path: { package_id: packageId } },
        body,
      }),
    ),
  );

export const useEditComment = (packageId: string) =>
  useCommentMutation(packageId, ({ id, ...body }: { id: string } & Schemas["EditComment"]) =>
    unwrap(api.PATCH("/v1/comments/{comment_id}", { params: { path: { comment_id: id } }, body })),
  );

export const useHideComment = (packageId: string) =>
  useCommentMutation(packageId, ({ id, reason }: { id: string; reason: string }) =>
    unwrap(
      api.POST("/v1/comments/{comment_id}/hide", {
        params: { path: { comment_id: id } },
        body: { reason },
      }),
    ),
  );

/** The reason a 422 gives (MENTION_NOT_ALLOWED, COMMENT_HIDDEN) in Azerbaijani; else the server's message. */
export function commentError(error: ApiError): string {
  const reason = error.details.reason;
  if (reason === "MENTION_NOT_ALLOWED") return t.mentionNotAllowed;
  if (reason === "COMMENT_HIDDEN") return t.hiddenEdit;
  return error.message;
}
