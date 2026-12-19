// Decision journal (B-38a), minimal mock flavour: history = the approvals (APPROVE entries);
// return / reject run the server's 403 → 409 VERSION_CONFLICT checks, then answer 409
// PACKAGE_NOT_READY (the decision panel arrives with W-38). Nothing is ever returned here,
// so resubmit always finds no open return — the same answer the API gives.
import { http } from "msw";
import { MockError } from "../domain/audit";
import { rulesFor } from "../engine";
import { info } from "../engine/status";
import { id } from "../ids";
import type { MockDb } from "../store";
import type { Pkg } from "../types";
import { userRef } from "../views/records";
import {
  body,
  currentUser,
  expectVersion,
  json,
  packageOf,
  requirePermission,
  route,
  type Ctx,
} from "./http";

const history = (db: MockDb, p: Pkg) =>
  p.approvals.map((a) => ({
    id: id.decision(p.id, a.package_version),
    kind: "APPROVE" as const,
    package_version: a.package_version,
    requirement_set_version: a.requirement_set_version,
    actor: userRef(db, a.approver_id),
    reason: null,
    required_work: null,
    responsible: null,
    due_date: null,
    approval_id: id.approval(p.id, a.package_version),
    created_at: a.created_at,
  }));

const notReady = (db: MockDb, p: Pkg, az: string, en: string) =>
  new MockError("PACKAGE_NOT_READY", { az, en }, 409, { status: info(db, p).status });

const decide = (ctx: Ctx, path: string) =>
  http.post(
    path,
    route(ctx, async ({ request, params }, db) => {
      requirePermission(currentUser(db, request), "APPROVE_PACKAGE");
      const p = packageOf(db, params.package_id);
      const b = await body(request);
      expectVersion(p, b.expected_version);
      const rs = rulesFor(db, p).version;
      if (b.expected_requirement_set_version !== rs)
        throw new MockError(
          "VERSION_CONFLICT",
          {
            az: `Paket v${p.version}-ə yenilənib; səhifəni yeniləyin.`,
            en: `The package has been updated to v${p.version}; refresh the page.`,
          },
          409,
          {
            current_requirement_set_version: rs,
            expected_requirement_set_version: b.expected_requirement_set_version,
          },
        );
      throw notReady(
        db,
        p,
        "Bu qərar demo rejimində hələ mövcud deyil.",
        "This decision is not available in demo mode yet.",
      );
    }),
  );

export const decisionHandlers = (ctx: Ctx) => [
  http.get(
    "*/v1/packages/:package_id/decisions",
    route(ctx, ({ request, params }, db) => {
      currentUser(db, request);
      return json({ items: history(db, packageOf(db, params.package_id)) });
    }),
  ),
  decide(ctx, "*/v1/packages/:package_id/return-for-revision"),
  decide(ctx, "*/v1/packages/:package_id/reject"),
  http.post(
    "*/v1/packages/:package_id/resubmit",
    route(ctx, async ({ request, params }, db) => {
      requirePermission(currentUser(db, request), "EDIT_PACKAGE");
      const p = packageOf(db, params.package_id);
      expectVersion(p, (await body(request)).expected_version);
      throw notReady(db, p, "Paket düzəlişə qaytarılmayıb.", "The package has not been returned.");
    }),
  ),
];
