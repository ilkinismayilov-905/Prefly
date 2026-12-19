import { unwrap } from "@payproof/api-client";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import type { InsightScope } from "./insights";

export const dashboardKeys = {
  all: ["dashboard"] as const,
  scoped: (scope: InsightScope) => [...dashboardKeys.all, scope] as const,
};

/** Counters and metrics of the packages the scope filters select (same set the list shows). */
export const useDashboard = (scope: InsightScope = {}) =>
  useQuery({
    queryKey: dashboardKeys.scoped(scope),
    queryFn: ({ signal }) => unwrap(api.GET("/v1/dashboard", { params: { query: scope }, signal })),
    placeholderData: keepPreviousData,
  });
