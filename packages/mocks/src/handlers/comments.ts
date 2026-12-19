// Internal comments (B-42), minimal mock flavour: kept per store (a reset forgets them), the
// server's permission, mention and hide rules; no MENTION notifications here (W-42 adds them).
import type { Schemas } from "@payproof/api-client";
import { http } from "msw";
import { MockError } from "../domain/audit";
import { slugOf } from "../ids";
import { can } from "../permissions";
import type { MockDb } from "../store";
import type { User } from "../types";
import { userRef } from "../views/records";
import {
  badRequest,
  body,
  currentUser,
  json,
  notFound,
  packageOf,
  requirePermission,
  route,
  type Ctx,
} from "./http";

type Comment = Schemas["Comment"] & { author_slug: string; mention_slugs: string[] };
const store = new WeakMap<MockDb, Comment[]>();
const all = (db: MockDb) => store.get(db) ?? store.set(db, []).get(db)!;
const commentId = (n: number) => `0193a000-0000-7000-8011-${String(n).padStart(12, "0")}`;
const invalid = (az: string, details: Record<string, unknown> = {}) =>
  new MockError("VALIDATION_ERROR", badRequest(az), 422, details);

const candidates = (db: MockDb) =>
  db.users
    .filter((u) => u.role !== "assignee")
    .sort((a, b) => a.full_name.localeCompare(b.full_name));

function mentions(db: MockDb, raw: unknown): string[] {
  const ids = Array.isArray(raw) ? raw.map(String) : [];
  const slugs = ids.map((i) => slugOf.user(i));
  const ok = new Set(candidates(db).map((u) => u.id));
  if (slugs.some((s) => !s || !ok.has(s)))
    throw invalid("Bu şəxsi qeyd etmək olmaz.", { reason: "MENTION_NOT_ALLOWED" });
  return [...new Set(slugs as string[])];
}

const text = (raw: unknown) => {
  const t = typeof raw === "string" ? raw.trim() : "";
  if (!t || t.length > 4000)
    throw invalid("Şərh mətni boş və ya çox uzundur.", { fields: { body: "length" } });
  return t;
};

const view = (c: Comment, reader: User): Schemas["Comment"] => {
  const { author_slug: _a, mention_slugs: _m, ...out } = c;
  const shown = !c.hidden_at || can(reader, "MODERATE_COMMENTS");
  return shown ? out : { ...out, body: null, mentions: [], hidden_reason: null };
};

function own(db: MockDb, raw: unknown): Comment {
  const c = all(db).find((x) => x.id === raw);
  if (!c) throw notFound();
  return c;
}

export const commentHandlers = (ctx: Ctx) => [
  http.get(
    "*/v1/packages/:package_id/comments",
    route(ctx, ({ request, params }, db) => {
      const me = currentUser(db, request);
      requirePermission(me, "VIEW");
      packageOf(db, params.package_id);
      const items = all(db).filter((c) => c.package_id === params.package_id);
      return json({ items: items.map((c) => view(c, me)) });
    }),
  ),
  http.get(
    "*/v1/packages/:package_id/mention-candidates",
    route(ctx, ({ request, params }, db) => {
      requirePermission(currentUser(db, request), "COMMENT");
      packageOf(db, params.package_id);
      const q = (new URL(request.url).searchParams.get("q") ?? "").toLocaleLowerCase();
      const items = candidates(db).filter((u) => u.full_name.toLocaleLowerCase().includes(q));
      return json({ items: items.slice(0, 20).map((u) => userRef(db, u.id)) });
    }),
  ),
  http.post(
    "*/v1/packages/:package_id/comments",
    route(ctx, async ({ request, params }, db) => {
      const me = currentUser(db, request);
      requirePermission(me, "COMMENT");
      const p = packageOf(db, params.package_id);
      const b = await body(request);
      const slugs = mentions(db, b.mention_user_ids);
      const target = (b.target ?? {}) as Schemas["CommentTarget"];
      if (!["PACKAGE", "VERSION", "ISSUE", "TASK"].includes(String(target.type)))
        throw invalid("Şərhin hədəfi yanlışdır.", { fields: { target: "type" } });
      const list = all(db);
      const c: Comment = {
        id: commentId(list.length + 1),
        package_id: String(params.package_id),
        package_version:
          target.type === "VERSION" ? (target.package_version ?? p.version) : p.version,
        target: {
          type: target.type,
          rule_id: target.rule_id ?? null,
          field_path: target.field_path ?? null,
          task_id: target.task_id ?? null,
        },
        parent_id: typeof b.parent_id === "string" ? b.parent_id : null,
        author: userRef(db, me.id),
        body: text(b.body),
        mentions: slugs.map((s) => userRef(db, s)),
        created_at: db.nowIso(),
        edited_at: null,
        hidden_at: null,
        hidden_by: null,
        hidden_reason: null,
        author_slug: me.id,
        mention_slugs: slugs,
      };
      list.push(c);
      return json(view(c, me), 201);
    }),
  ),
  http.patch(
    "*/v1/comments/:comment_id",
    route(ctx, async ({ request, params }, db) => {
      const me = currentUser(db, request);
      requirePermission(me, "COMMENT");
      const c = own(db, params.comment_id);
      if (c.author_slug !== me.id)
        throw new MockError(
          "FORBIDDEN",
          { az: "Yalnız müəllif dəyişə bilər.", en: "Only the author can edit." },
          403,
        );
      if (c.hidden_at)
        throw invalid("Gizlədilmiş şərh dəyişdirilmir.", { reason: "COMMENT_HIDDEN" });
      const b = await body(request);
      c.body = text(b.body);
      if (b.mention_user_ids !== undefined) {
        c.mention_slugs = mentions(db, b.mention_user_ids);
        c.mentions = c.mention_slugs.map((s) => userRef(db, s));
      }
      c.edited_at = db.nowIso();
      return json(view(c, me));
    }),
  ),
  http.post(
    "*/v1/comments/:comment_id/hide",
    route(ctx, async ({ request, params }, db) => {
      const me = currentUser(db, request);
      requirePermission(me, "COMMENT");
      const c = own(db, params.comment_id);
      if (c.author_slug !== me.id) requirePermission(me, "MODERATE_COMMENTS");
      const reason = String((await body(request)).reason ?? "").trim();
      if (reason.length < 5)
        throw invalid("Səbəb ən azı 5 simvol olmalıdır.", { fields: { reason: "length" } });
      if (!c.hidden_at)
        Object.assign(c, {
          hidden_at: db.nowIso(),
          hidden_by: userRef(db, me.id),
          hidden_reason: reason,
        });
      return json(view(c, me));
    }),
  ),
];
