import { ApiError, unwrap, type Schemas } from "@payproof/api-client";
import { api } from "@/lib/api";

type Group = Schemas["UploadProposedGroup"];

/** What the person picked for one invoice group ("" = nothing yet). */
export interface GroupChoice {
  customer: string;
  owner: string;
  order: string;
  delivery: string;
}

/**
 * Starting point of a group: the proposed customer (only when the evidence names one), the
 * current user as responsible, and a linked order / delivery note when exactly one is linked.
 */
export function defaultChoice(group: Group, ownerId: string): GroupChoice {
  const only = (kind: "ORDER" | "DELIVERY_NOTE") => {
    const links = group.links.filter((l) => l.kind === kind);
    return links.length === 1 ? links[0]!.file_id : "";
  };
  return {
    customer: group.customer_id ?? "",
    owner: ownerId,
    order: only("ORDER"),
    delivery: only("DELIVERY_NOTE"),
  };
}

/** Creation needs customer, invoice (always there) and a responsible person. */
export const missingForCreate = (c: Pick<GroupChoice, "customer" | "owner">) =>
  (["customer", "owner"] as const).filter((k) => !c[k]);

export type Confirmed =
  { state: "created"; accepted: Schemas["JobAccepted"] } | { state: "already" };

/**
 * Confirms one group. A repeat of the same choice replays the first answer (202); a different
 * choice for an invoice already confirmed is 409 ALREADY_CONFIRMED — a result, not a failure.
 */
export async function confirmGroup(
  sessionId: string,
  invoiceFileId: string,
  c: GroupChoice,
): Promise<Confirmed> {
  try {
    const accepted = await unwrap(
      api.POST("/v1/upload-sessions/{session_id}/groups", {
        params: { path: { session_id: sessionId } },
        body: {
          invoice_file_id: invoiceFileId,
          customer_id: c.customer,
          owner_id: c.owner,
          ...(c.order && { order_file_id: c.order }),
          ...(c.delivery && { delivery_file_id: c.delivery }),
        },
      }),
    );
    return { state: "created", accepted };
  } catch (e) {
    if (e instanceof ApiError && e.status === 409 && e.details.reason === "ALREADY_CONFIRMED")
      return { state: "already" };
    throw e;
  }
}
