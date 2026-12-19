import { unwrap, type Schemas } from "@payproof/api-client";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { importKeys } from "./queries";

const path = (id: string) => ({ params: { path: { batch_id: id } } });

/** Both actions answer with the whole batch: it replaces the cached one, the list is refetched. */
function useBatchAction(id: string, call: () => Promise<Schemas["ImportBatch"]>) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: call,
    onSuccess: (batch) => {
      client.setQueryData(importKeys.detail(id), batch);
      return client.invalidateQueries({ queryKey: importKeys.list() });
    },
  });
}

/** FAILED + PROCESSING_ERROR items go back to the queue; the server decides which qualify. */
export const useRetryFailed = (id: string) =>
  useBatchAction(id, () =>
    unwrap(api.POST("/v1/import-batches/{batch_id}/retry-failed", path(id))),
  );

/** QUEUED items become CANCELLED; items already being processed are left alone. */
export const useCancelUnstarted = (id: string) =>
  useBatchAction(id, () =>
    unwrap(api.POST("/v1/import-batches/{batch_id}/cancel-unstarted", path(id))),
  );

/** The server-built CSV error report (the same rows as the JSON report). */
export const errorReportCsv = (id: string) =>
  unwrap(
    api.GET("/v1/import-batches/{batch_id}/error-report", {
      params: { path: { batch_id: id }, query: { format: "csv" } },
      parseAs: "text",
    }),
  ) as Promise<string>;
