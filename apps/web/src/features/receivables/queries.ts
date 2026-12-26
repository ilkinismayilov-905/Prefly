import { type Schemas, unwrap } from "@payproof/api-client";
import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import type { ReportQuery } from "./report-url";

export const receivableKeys = {
  all: ["receivable"] as const,
  forPackage: (packageId: string) => [...receivableKeys.all, packageId] as const,
};

export const useReceivable = (packageId: string, enabled: boolean = true) =>
  useQuery({
    queryKey: receivableKeys.forPackage(packageId),
    queryFn: ({ signal }) =>
      unwrap(
        api.GET("/v1/packages/{package_id}/receivable", {
          params: { path: { package_id: packageId } },
          signal,
        }),
      ),
    enabled: enabled && Boolean(packageId),
  });

export const useRecordPayment = (packageId: string) => {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (body: Schemas["RecordPayment"]) =>
      unwrap(
        api.POST("/v1/packages/{package_id}/receivable/payments", {
          params: { path: { package_id: packageId } },
          body,
        }),
      ),
    onSuccess: () => client.invalidateQueries({ queryKey: receivableKeys.forPackage(packageId) }),
  });
};

export const useReverseEntry = (packageId: string) => {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ entryId, body }: { entryId: string; body: Schemas["ReverseEntry"] }) =>
      unwrap(
        api.POST("/v1/receivable-entries/{entry_id}/reverse", {
          params: { path: { entry_id: entryId } },
          body,
        }),
      ),
    onSuccess: () => client.invalidateQueries({ queryKey: receivableKeys.forPackage(packageId) }),
  });
};

export const useReceivableReport = (query: ReportQuery) =>
  useQuery({
    queryKey: [...receivableKeys.all, "report", query] as const,
    // the operation also serves CSV, so its success type is a union: this call is the JSON one
    queryFn: ({ signal }) =>
      unwrap(api.GET("/v1/receivables", { params: { query }, signal })) as Promise<
        Schemas["ReceivableReport"]
      >,
    placeholderData: keepPreviousData,
  });

/** The server-built CSV of every filtered row. */
export const receivableReportCsv = (query: ReportQuery) =>
  unwrap(api.GET("/v1/receivables", { params: { query }, parseAs: "text" })) as Promise<string>;

/** The draft of an overdue reminder; fetched on demand, nothing is sent or stored. */
export const useReminderPreview = (packageId: string, enabled: boolean) =>
  useQuery({
    queryKey: [...receivableKeys.forPackage(packageId), "reminder"] as const,
    queryFn: ({ signal }) =>
      unwrap(
        api.GET("/v1/packages/{package_id}/receivable/reminder-preview", {
          params: { path: { package_id: packageId } },
          signal,
        }),
      ),
    enabled,
    retry: false,
  });
