import { unwrap } from "@payproof/api-client";
import { api } from "@/lib/api";

export const importKeys = {
  all: ["import-batches"] as const,
  list: () => [...importKeys.all, "list"] as const,
  detail: (id: string) => [...importKeys.all, "detail", id] as const,
};

export const fetchImportBatch = (id: string, signal?: AbortSignal) =>
  unwrap(api.GET("/v1/import-batches/{batch_id}", { params: { path: { batch_id: id } }, signal }));

export const fetchImportBatches = (signal?: AbortSignal) =>
  unwrap(api.GET("/v1/import-batches", { params: { query: { limit: 50 } }, signal }));
