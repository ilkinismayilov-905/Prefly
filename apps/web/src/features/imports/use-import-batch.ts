import type { Schemas } from "@payproof/api-client";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { fetchImportBatch, importKeys } from "./queries";

export const POLL_MS = 2000;

/** Open items: a worker may still change them, so the batch is read again until none is left. */
export const isSettled = (batch: Schemas["ImportBatch"] | undefined) =>
  batch !== undefined && batch.batch.progress.queued + batch.batch.progress.processing === 0;

/**
 * One batch read from the server (a reload restores it). While items are QUEUED or PROCESSING
 * it polls every 2 s (not in a background tab); once settled it stops.
 */
export const useImportBatch = (id: string, intervalMs = POLL_MS) =>
  useQuery({
    queryKey: importKeys.detail(id),
    queryFn: ({ signal }) => fetchImportBatch(id, signal),
    refetchInterval: (query) =>
      query.state.error || isSettled(query.state.data) ? false : intervalMs,
    placeholderData: keepPreviousData,
  });
