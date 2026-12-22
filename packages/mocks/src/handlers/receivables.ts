// Receivables (B-45a), minimal mock: the demo has no ledger, so the view is 404 and the writes
// check the server's permission first, then answer 404 as well (shortcut: no ledger is stored).
import { http } from "msw";
import { currentUser, notFound, requirePermission, route, type Ctx } from "./http";

export const receivableHandlers = (ctx: Ctx) => [
  http.get(
    "*/v1/packages/:package_id/receivable",
    route(ctx, ({ request }, db) => {
      currentUser(db, request);
      throw notFound();
    }),
  ),
  http.post(
    "*/v1/packages/:package_id/receivable/payments",
    route(ctx, ({ request }, db) => {
      requirePermission(currentUser(db, request), "MANAGE_RECEIVABLES");
      throw notFound();
    }),
  ),
  http.post(
    "*/v1/receivable-entries/:entry_id/reverse",
    route(ctx, ({ request }, db) => {
      requirePermission(currentUser(db, request), "MANAGE_RECEIVABLES");
      throw notFound();
    }),
  ),
];
