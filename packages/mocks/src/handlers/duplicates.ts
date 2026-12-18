// Duplicate review of a live package: same customer only; a soft match can be dismissed with a reason.
import { http } from "msw";
import { log, MockError } from "../domain/audit";
import { info } from "../engine/status";
import { id } from "../ids";
import type { MockDb } from "../store";
import type { Pkg } from "../types";
import { userRef } from "../views/records";
import {
  body,
  currentUser,
  json,
  packageOf,
  requirePermission,
  required,
  route,
  type Ctx,
} from "./http";

const key = (n: string) => n.toLowerCase().replace(/[^a-z0-9]/g, "");

function matches(db: MockDb, p: Pkg) {
  return db.packages
    .filter((o) => o.id !== p.id && !o.deleted && o.customer_id === p.customer_id)
    .flatMap((o) => {
      const same = key(o.invoice_number) === key(p.invoice_number);
      const soft =
        o.invoice.total === p.invoice.total &&
        o.currency === p.currency &&
        o.invoice_date === p.invoice_date;
      if (!same && !soft) return [];
      const reasons = same
        ? [
            o.invoice_number === p.invoice_number
              ? "SAME_NUMBER_AND_CUSTOMER"
              : "SAME_NUMBER_FORMAT_ONLY",
          ]
        : ["SAME_AMOUNT_AND_DATE", "SAME_AMOUNT_CURRENCY"];
      return [
        {
          package_id: id.pkg(o.id),
          invoice_number: o.invoice_number,
          status: info(db, o).status,
          version_no: o.version,
          hard: same,
          reasons,
        },
      ];
    });
}

const review = (db: MockDb, p: Pkg) => {
  const d = db.dismissals.get(p.id);
  return {
    matches: matches(db, p),
    dismissal: d ? { reason: d.reason, by: userRef(db, d.by), at: d.at } : null,
  };
};

export const duplicateHandlers = (ctx: Ctx) => [
  http.get(
    "*/v1/packages/:package_id/duplicates",
    route(ctx, ({ request, params }, db) => {
      currentUser(db, request);
      return json(review(db, packageOf(db, params.package_id)));
    }),
  ),
  http.post(
    "*/v1/packages/:package_id/duplicates/dismiss",
    route(ctx, async ({ request, params }, db) => {
      const user = currentUser(db, request);
      requirePermission(user, "EDIT_PACKAGE");
      const p = packageOf(db, params.package_id);
      const reason = required((await body(request)).reason, "reason").trim();
      if (reason.length < 10)
        throw new MockError(
          "VALIDATION_ERROR",
          {
            az: "Səbəb ən azı 10 simvol olmalıdır.",
            en: "The reason needs at least 10 characters.",
          },
          422,
          { fields: { reason: "Ən azı 10 simvol." } },
        );
      if (matches(db, p).some((m) => m.hard))
        throw new MockError(
          "DUPLICATE_INVOICE",
          {
            az: "Eyni faktura artıq mövcuddur — bu təkrar gizlədilə bilməz.",
            en: "This invoice already exists and cannot be dismissed.",
          },
          409,
        );
      if (db.dismissals.get(p.id)?.reason !== reason) {
        db.dismissals.set(p.id, { reason, by: user.id, at: db.tick() });
        log(db, {
          actor: user.id,
          action: "duplicate.dismissed",
          message: `Mümkün təkrar qeydə alındı: ${reason}`,
          pkg: p.id,
          objectType: "duplicate",
        });
      }
      return json(review(db, p));
    }),
  ),
];
