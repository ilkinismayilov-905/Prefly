import { type Schemas, unwrap } from "@payproof/api-client";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";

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
