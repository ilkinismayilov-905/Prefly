// Customer profile writes (MANAGE_CUSTOMERS): create, edit, archive/restore, history + requirement preview.
import { http } from "msw";
import { MockError } from "../domain/audit";
import { info } from "../engine/status";
import { id, slugOf } from "../ids";
import type { MockDb } from "../store";
import type { Customer, CustomerEvent, User } from "../types";
import { customer, userRef } from "../views/records";
import {
  badRequest,
  body,
  currentUser,
  json,
  notFound,
  requirePermission,
  required,
  route,
  type Ctx,
} from "./http";

type Field = Exclude<keyof Customer, "id" | "requirement_sets" | "archived_at" | "history">;
const TEXT = "name voen external_id contact_name contact_phone finance_email".split(" ") as Field[];
const FIELDS: Field[] = [...TEXT, "payment_term_days"];
const invalid = (field: string, text: string) =>
  new MockError("VALIDATION_ERROR", badRequest(text), 422, { fields: { [field]: text } });
const str = (v: unknown) => (v === null || v === undefined ? null : String(v));

/** Validated profile fields present in the body (null clears an optional one). */
function profile(b: Record<string, unknown>) {
  const out: Partial<Record<Field, string | number | null>> = {};
  for (const f of FIELDS) if (f in b) out[f] = b[f] as string | number | null;
  for (const f of TEXT) {
    const v = out[f];
    if (v !== undefined && v !== null && typeof v !== "string") throw invalid(f, "Mətn olmalıdır.");
    if (v !== undefined && ["name", "voen"].includes(f) && !String(v ?? "").trim())
      throw invalid(f, "Məcburi sahə.");
  }
  const mail = out.finance_email;
  if (out.voen !== undefined && !/^[0-9]{10}$/.test(String(out.voen)))
    throw invalid("voen", "VÖEN 10 rəqəmdən ibarət olmalıdır.");
  if (typeof mail === "string" && !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(mail))
    throw invalid("finance_email", "E-poçt formatı yanlışdır.");
  const d = out.payment_term_days;
  if (d !== undefined && d !== null && !(Number.isInteger(d) && +d >= 0 && +d <= 365))
    throw invalid("payment_term_days", "0–365 arası tam ədəd olmalıdır.");
  return out;
}

const find = (db: MockDb, uuid: unknown) => {
  const c = db.customers.find((x) => x.id === slugOf.customer(String(uuid)));
  if (!c) throw notFound();
  return c;
};
const record = (db: MockDb, c: Customer, actor: User, ev: Omit<CustomerEvent, "at" | "actor">) =>
  (c.history ??= []).push({ at: db.nowIso(), actor: actor.id, ...ev });
const duplicates = (db: MockDb, voen: string, except?: string) =>
  db.customers.filter((x) => x.voen === voen && x.id !== except);
const ARCHIVED = {
  az: "Arxivlənmiş müştəri dəyişdirilə bilməz.",
  en: "An archived customer cannot be edited.",
};
const taken = (dups: Customer[]) =>
  new MockError(
    "DUPLICATE_VOEN",
    { az: "Bu VÖEN başqa müştəridə var.", en: "Another customer already has this VÖEN." },
    409,
    { existing: dups.map((x) => ({ id: id.customer(x.id), name: x.name })) },
  );

const DEFAULT_RULES = {
  version: 1,
  require_po: true,
  require_delivery: true,
  require_signature: false,
  tolerance: "0.01",
  reason: "İlkin qayda dəsti (müştəri əlavə olunarkən).",
};

export const customerHandlers = (ctx: Ctx) => [
  http.post(
    "*/v1/customers",
    route(ctx, async ({ request }, db) => {
      const user = currentUser(db, request);
      requirePermission(user, "MANAGE_CUSTOMERS");
      const b = await body(request);
      required(b.name, "name");
      required(b.voen, "voen");
      const p = profile(b);
      const dups = duplicates(db, String(p.voen));
      if (dups.length && b.confirm_duplicate_voen !== true) throw taken(dups);
      const n = Math.max(0, ...db.customers.map((x) => Number(x.id.slice(1)))) + 1;
      const c: Customer = {
        id: `c${n}`,
        name: String(p.name),
        voen: String(p.voen),
        external_id: str(p.external_id) ?? "",
        contact_name: str(p.contact_name),
        contact_phone: str(p.contact_phone),
        finance_email: str(p.finance_email),
        payment_term_days: (p.payment_term_days as number | null | undefined) ?? null,
        archived_at: null,
        requirement_sets: [
          { ...DEFAULT_RULES, effective_from: db.nowIso().slice(0, 10), approved_by: user.id },
        ],
        history: [],
      };
      db.customers.push(c);
      record(db, c, user, { action: "created", changes: [] });
      return json(customer(db, c), 201);
    }),
  ),
  http.patch(
    "*/v1/customers/:customer_id",
    route(ctx, async ({ request, params }, db) => {
      const user = currentUser(db, request);
      requirePermission(user, "MANAGE_CUSTOMERS");
      const c = find(db, params.customer_id);
      if (c.archived_at) throw new MockError("CUSTOMER_ARCHIVED", ARCHIVED, 409);
      const p = profile(await body(request));
      if (p.voen !== undefined && p.voen !== c.voen) {
        const dups = duplicates(db, String(p.voen), c.id);
        if (dups.length) throw taken(dups);
      }
      const changes: CustomerEvent["changes"] = [];
      for (const f of FIELDS) {
        const next = p[f];
        if (next === undefined || str(next) === str(c[f])) continue;
        changes.push({ field: f, before: str(c[f]), after: str(next) });
        Object.assign(c, { [f]: next });
      }
      if (changes.length) record(db, c, user, { action: "updated", changes });
      return json(customer(db, c));
    }),
  ),
  ...(["archive", "restore"] as const).map((verb) =>
    http.post(
      `*/v1/customers/:customer_id/${verb}`,
      route(ctx, ({ request, params }, db) => {
        const user = currentUser(db, request);
        requirePermission(user, "MANAGE_CUSTOMERS");
        const c = find(db, params.customer_id);
        if (!!c.archived_at !== (verb === "restore")) return json(customer(db, c)); // idempotent
        c.archived_at = verb === "archive" ? db.nowIso() : null;
        record(db, c, user, { action: verb === "archive" ? "archived" : "restored", changes: [] });
        return json(customer(db, c));
      }),
    ),
  ),
  http.get(
    "*/v1/customers/:customer_id/contracts",
    route(ctx, ({ request, params }, db) => {
      currentUser(db, request);
      find(db, params.customer_id);
      return json({ items: [] });
    }),
  ),
  // shortcut: the mock does not store the file or its review items; it answers the shape only
  http.post(
    "*/v1/customers/:customer_id/contracts",
    route(ctx, ({ request, params }, db) => {
      requirePermission(currentUser(db, request), "MANAGE_REQUIREMENTS");
      find(db, params.customer_id);
      return json(
        {
          id: params.customer_id,
          version: 1,
          status: "ACTIVE",
          effective_from: "2026-01-01",
          sha256: "0".repeat(64),
          filename: "contract.pdf",
          content_type: "application/pdf",
          created_at: new Date(0).toISOString(),
        },
        201,
      );
    }),
  ),
  http.get(
    "*/v1/customers/:customer_id/contract-reviews",
    route(ctx, ({ request, params }, db) => {
      currentUser(db, request);
      find(db, params.customer_id);
      return json({ items: [] });
    }),
  ),
  http.post(
    "*/v1/contract-reviews/:review_id/accept",
    route(ctx, ({ request, params }, db) => {
      currentUser(db, request);
      return json({
        id: params.review_id,
        contract_id: params.review_id,
        reason: "CONFLICT",
        value: "",
        status: "ACCEPTED",
        created_at: new Date(0).toISOString(),
      });
    }),
  ),
  http.post(
    "*/v1/contract-reviews/:review_id/dismiss",
    route(ctx, ({ request, params }, db) => {
      currentUser(db, request);
      return json({
        id: params.review_id,
        contract_id: params.review_id,
        reason: "CONFLICT",
        value: "",
        status: "DISMISSED",
        created_at: new Date(0).toISOString(),
      });
    }),
  ),
  http.post(
    "*/v1/contract-reviews/:review_id/reopen",
    route(ctx, ({ request, params }, db) => {
      currentUser(db, request);
      return json({
        id: params.review_id,
        contract_id: params.review_id,
        reason: "CONFLICT",
        value: "",
        status: "OPEN",
        created_at: new Date(0).toISOString(),
      });
    }),
  ),
  http.get(
    "*/v1/customers/:customer_id/history",
    route(ctx, ({ request, params }, db) => {
      currentUser(db, request);
      const c = find(db, params.customer_id);
      const items = (c.history ?? []).map((e, i) => ({
        ...e,
        id: id.customerEvent(c.id, i + 1),
        actor: e.actor ? userRef(db, e.actor) : null,
      }));
      return json({ items: items.reverse() });
    }),
  ),
  http.post(
    "*/v1/customers/:customer_id/requirements/preview",
    route(ctx, async ({ request, params }, db) => {
      requirePermission(currentUser(db, request), "MANAGE_REQUIREMENTS");
      const c = find(db, params.customer_id);
      const b = await body(request);
      const cur = c.requirement_sets.at(-1)!;
      const tol = required(b.tolerance, "tolerance");
      if (!/^(0\.\d{2}|1\.00)$/.test(tol)) throw invalid("tolerance", "0.00–1.00");
      const pt = b.price_tolerance ?? null;
      if (pt !== null && !/^(0\.\d{2}|1\.00)$/.test(String(pt)))
        throw invalid("price_tolerance", "0.00–1.00");
      const next: Record<string, unknown> = { ...b, tolerance: tol, price_tolerance: pt };
      const keys =
        "require_po require_delivery require_signature tolerance price_tolerance effective_from";
      const changes = (keys.split(" ") as (keyof typeof cur)[])
        .filter((f) => str(next[f]) !== str(cur[f]))
        .map((f) => ({ field: f, before: str(cur[f]), after: str(next[f]) }));
      const st = db.packages
        .filter((x) => x.customer_id === c.id && !x.deleted)
        .map((x) => info(db, x).status)
        .filter((s) => s !== "EXPORTED");
      const ready = st.filter((s) => s === "APPROVED_READY" || s === "READY_FOR_APPROVAL");
      return json({ changes, affected_packages: st.length, approvals_invalidated: ready.length });
    }),
  ),
];
