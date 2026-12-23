import { unwrap } from "@payproof/api-client";
import { useQuery } from "@tanstack/react-query";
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
