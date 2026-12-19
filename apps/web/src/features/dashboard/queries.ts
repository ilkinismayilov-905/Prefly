import { unwrap } from "@payproof/api-client";
import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import type { DashFilters } from "./filters";

export const dashboardKeys = {
  all: ["dashboard"] as const,
  filtered: (filters: DashFilters) => [...dashboardKeys.all, filters] as const,
};

/** The dashboard of the packages the filters select; no filters → the whole company. */
export const useDashboard = (filters: DashFilters = {}) =>
  useQuery({
    queryKey: dashboardKeys.filtered(filters),
    queryFn: ({ signal }) =>
      unwrap(api.GET("/v1/dashboard", { params: { query: filters }, signal })),
    placeholderData: (previous) => previous,
  });
