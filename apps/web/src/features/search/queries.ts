import { unwrap } from "@payproof/api-client";
import { useQuery } from "@tanstack/react-query";
import { useCustomers } from "@/features/customers";
import { api } from "@/lib/api";
import { matchCustomers } from "./describe";

export const MIN_QUERY = 2;

export function useSearch(input: string) {
  const q = input.trim();
  const enabled = q.length >= MIN_QUERY;
  const packages = useQuery({
    queryKey: ["search", q],
    queryFn: ({ signal }) =>
      unwrap(api.GET("/v1/packages", { params: { query: { q, limit: 8 } }, signal })),
    enabled,
  });
  const customers = useCustomers();
  return {
    packages: enabled ? (packages.data?.items ?? []) : [],
    customers: enabled ? matchCustomers(customers.data ?? [], q) : [],
    isPending: enabled && packages.isPending,
  };
}
