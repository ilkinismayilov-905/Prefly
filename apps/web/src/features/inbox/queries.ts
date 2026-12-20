import { unwrap } from "@payproof/api-client";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";

export const inboxKeys = {
  all: ["inbox"] as const,
  review: () => [...inboxKeys.all, "review"] as const,
};

export const useInboxReview = () =>
  useQuery({
    queryKey: inboxKeys.review(),
    queryFn: ({ signal }) => unwrap(api.GET("/v1/inbox/review", { signal })),
    select: (list) => list.items,
  });

export const useReprocessInbox = () => {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (messageId: string) =>
      unwrap(
        api.POST("/v1/inbox/messages/{message_id}/reprocess", {
          params: { path: { message_id: messageId } },
        }),
      ),
    onSuccess: () => client.invalidateQueries({ queryKey: inboxKeys.all }),
  });
};
