import { unwrap, type ApiError, type Schemas } from "@payproof/api-client";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
// files, not indexes: those features import this one
import { dashboardKeys } from "@/features/dashboard/queries";
import { packageKeys } from "@/features/packages/queries";
import { taskKeys } from "@/features/tasks/queries";
import { api } from "@/lib/api";

export const customerKeys = {
  all: ["customers"] as const,
  history: (id: string) => [...customerKeys.all, "history", id] as const,
  contracts: (id: string) => [...customerKeys.all, "contracts", id] as const,
  reviews: (id: string) => [...customerKeys.all, "reviews", id] as const,
  registry: (q: string, archived: boolean) =>
    [...customerKeys.all, "registry", q, archived] as const,
};

export const useCustomers = () =>
  useQuery({
    queryKey: customerKeys.all,
    queryFn: ({ signal }) => unwrap(api.GET("/v1/customers", { signal })),
    select: (data) => data.items,
    staleTime: 5 * 60_000, // changes rarely (rule sets, W-15)
  });

/** Registry list: server-side search (`q`) and the archived toggle; kept apart from the rules list. */
export const useCustomerRegistry = (q: string, includeArchived: boolean) =>
  useQuery({
    queryKey: customerKeys.registry(q, includeArchived),
    queryFn: ({ signal }) =>
      unwrap(
        api.GET("/v1/customers", {
          params: { query: { q: q || undefined, include_archived: includeArchived || undefined } },
          signal,
        }),
      ),
    select: (data) => data.items,
    placeholderData: (previous) => previous,
  });

/** Every rule set version of a customer, newest first (immutable history). */
export const useRequirementHistory = (customerId: string, enabled = true) =>
  useQuery({
    queryKey: customerKeys.history(customerId),
    queryFn: ({ signal }) =>
      unwrap(
        api.GET("/v1/customers/{customer_id}/requirements", {
          params: { path: { customer_id: customerId } },
          signal,
        }),
      ),
    select: (data) => data.items,
    enabled,
  });

export type NewRequirementSet = {
  require_po: boolean;
  require_delivery: boolean;
  require_signature: boolean;
  tolerance: string;
  /** R-005; omitted = exact price match. */
  price_tolerance?: string;
  effective_from: string;
  reason: string;
  expected_version: number;
};

/**
 * Approver only. A new version re-validates the customer's packages and voids their approvals,
 * so packages, the dashboard and tasks are refreshed too.
 */
export function useCreateRequirementSet(customerId: string) {
  const client = useQueryClient();
  return useMutation<Schemas["RequirementSet"], ApiError, NewRequirementSet>({
    mutationFn: (body) =>
      unwrap(
        api.POST("/v1/customers/{customer_id}/requirements", {
          params: { path: { customer_id: customerId } },
          body,
        }),
      ),
    onSettled: () =>
      Promise.all(
        [customerKeys.all, packageKeys.all, dashboardKeys.all, taskKeys.all].map((queryKey) =>
          client.invalidateQueries({ queryKey }),
        ),
      ),
  });
}

export type RulePreviewBody = Omit<NewRequirementSet, "reason" | "expected_version">;

/**
 * What approving this rule set would do, counted by the server with the same code that applies
 * it (nothing is saved). Fetched only while the form differs from the current version.
 */
export const useRulePreview = (customerId: string, body: RulePreviewBody, enabled: boolean) =>
  useQuery({
    queryKey: [...customerKeys.all, "preview", customerId, body] as const,
    queryFn: ({ signal }) =>
      unwrap(
        api.POST("/v1/customers/{customer_id}/requirements/preview", {
          params: { path: { customer_id: customerId } },
          body,
          signal,
        }),
      ),
    enabled,
    placeholderData: (previous) => previous,
    staleTime: 0,
    retry: false,
  });

/** One customer for the profile page: the list has no per-id endpoint, so it is read from the full list. */
export const useCustomerProfile = (id: string) =>
  useQuery({
    queryKey: customerKeys.registry("", true),
    queryFn: ({ signal }) =>
      unwrap(api.GET("/v1/customers", { params: { query: { include_archived: true } }, signal })),
    select: (data) => data.items.find((c) => c.id === id) ?? null,
  });

/** Profile events of a customer (created, edited, archived, restored, rule set approved), newest first. */
export const useCustomerHistory = (id: string) =>
  useQuery({
    queryKey: [...customerKeys.all, "profile-history", id] as const,
    queryFn: ({ signal }) =>
      unwrap(
        api.GET("/v1/customers/{customer_id}/history", {
          params: { path: { customer_id: id } },
          signal,
        }),
      ),
    select: (data) => data.items,
  });

/** Contract versions of a customer, newest first. */
export const useCustomerContracts = (id: string) =>
  useQuery({
    queryKey: customerKeys.contracts(id),
    queryFn: ({ signal }) =>
      unwrap(
        api.GET("/v1/customers/{customer_id}/contracts", {
          params: { path: { customer_id: id } },
          signal,
        }),
      ),
    select: (data) => data.items,
  });

export type CustomerFields = Schemas["CustomerInput"] & { confirm_duplicate_voen?: boolean };

const refreshCustomers = (client: ReturnType<typeof useQueryClient>) =>
  client.invalidateQueries({ queryKey: customerKeys.all });

/** MANAGE_CUSTOMERS. A VÖEN that exists answers 409 DUPLICATE_VOEN (`details.existing`): retry with the confirm flag. */
export function useCreateCustomer() {
  const client = useQueryClient();
  return useMutation<Schemas["Customer"], ApiError, CustomerFields>({
    mutationFn: (body) =>
      unwrap(
        api.POST("/v1/customers", {
          body: body as Schemas["CustomerInput"] & { name: string; voen: string },
        }),
      ),
    onSettled: () => refreshCustomers(client),
  });
}

/** Partial update; an archived customer answers 409 CUSTOMER_ARCHIVED. */
export function useUpdateCustomer(id: string) {
  const client = useQueryClient();
  return useMutation<Schemas["Customer"], ApiError, Partial<CustomerFields>>({
    mutationFn: (body) =>
      unwrap(
        api.PATCH("/v1/customers/{customer_id}", { params: { path: { customer_id: id } }, body }),
      ),
    onSettled: () => refreshCustomers(client),
  });
}

/** Idempotent soft archive / restore; packages and history stay. */
export function useArchiveCustomer(id: string) {
  const client = useQueryClient();
  return useMutation<Schemas["Customer"], ApiError, "archive" | "restore">({
    mutationFn: (action) =>
      unwrap(
        api.POST(`/v1/customers/{customer_id}/${action}`, {
          params: { path: { customer_id: id } },
        }),
      ),
    onSettled: () => refreshCustomers(client),
  });
}

export const useContractReviews = (id: string) =>
  useQuery({
    queryKey: customerKeys.reviews(id),
    queryFn: ({ signal }) =>
      unwrap(
        api.GET("/v1/customers/{customer_id}/contract-reviews", {
          params: { path: { customer_id: id } },
          signal,
        }),
      ),
    select: (data) => data.items,
  });

export type DecideContractReviewInput =
  | { review_id: string; action: "accept"; expected_version: number; note?: string }
  | { review_id: string; action: "dismiss"; note: string };

export function useDecideContractReview() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (input: DecideContractReviewInput) =>
      unwrap(
        input.action === "accept"
          ? api.POST("/v1/contract-reviews/{review_id}/accept", {
              params: { path: { review_id: input.review_id } },
              body: { expected_version: input.expected_version, note: input.note },
            })
          : api.POST("/v1/contract-reviews/{review_id}/dismiss", {
              params: { path: { review_id: input.review_id } },
              body: { note: input.note },
            }),
      ),
    onSettled: () =>
      Promise.all(
        [customerKeys.all, packageKeys.all, dashboardKeys.all, taskKeys.all].map((queryKey) =>
          client.invalidateQueries({ queryKey }),
        ),
      ),
  });
}
