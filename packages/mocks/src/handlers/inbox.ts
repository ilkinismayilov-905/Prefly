// Inbound mail review queue (B-43b), minimal mock flavour: the demo company has no inbound mail,
// so the queue is empty and no message id exists. Permission (EDIT_PACKAGE) matches the server.
import { http } from "msw";
import type { Ctx } from "./http";
import { currentUser, json, notFound, requirePermission, route } from "./http";

export const inboxHandlers = (ctx: Ctx) => [
  http.get(
    "*/v1/inbox/review",
    route(ctx, ({ request }, db) => {
      requirePermission(currentUser(db, request), "EDIT_PACKAGE");
      return json({ items: [] });
    }),
  ),
  http.post(
    "*/v1/inbox/messages/:message_id/reprocess",
    route(ctx, ({ request }, db) => {
      requirePermission(currentUser(db, request), "EDIT_PACKAGE");
      throw notFound();
    }),
  ),
];
