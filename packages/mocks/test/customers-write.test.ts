import { unwrap } from "@payproof/api-client";
import { describe, expect, it } from "vitest";
import { id } from "../src/ids";
import { as, mock } from "./api";
import { assertSchema } from "./contract";

const NEW = { name: "Yeni MMC", voen: "1234567890", payment_term_days: 30 };

describe("customer write handlers", () => {
  it("creates a customer; duplicate VÖEN is 409 until confirmed", async () => {
    const api = await as("u1");
    const c = await unwrap(api.POST("/v1/customers", { body: NEW }));
    assertSchema("Customer", c);
    expect(c.archived_at).toBeNull();
    await expect(api.POST("/v1/customers", { body: NEW })).rejects.toMatchObject({
      code: "DUPLICATE_VOEN",
      details: { existing: [{ id: c.id, name: "Yeni MMC" }] },
    });
    const dup = await unwrap(
      api.POST("/v1/customers", { body: { ...NEW, confirm_duplicate_voen: true } }),
    );
    expect(dup.id).not.toBe(c.id);
    await expect(
      api.POST("/v1/customers", { body: { name: "X", voen: "12" } }),
    ).rejects.toMatchObject({ code: "VALIDATION_ERROR" });
  });

  it("archive hides from the list, include_archived shows it, edit is 409, restore is idempotent", async () => {
    const api = await as("u1");
    const c = await unwrap(api.POST("/v1/customers", { body: NEW }));
    const path = { params: { path: { customer_id: c.id } } };
    await unwrap(api.POST("/v1/customers/{customer_id}/archive", path));
    await unwrap(api.POST("/v1/customers/{customer_id}/archive", path));
    const ids = async (query = {}) =>
      (await unwrap(api.GET("/v1/customers", { params: { query } }))).items.map((x) => x.id);
    expect(await ids()).not.toContain(c.id);
    expect(await ids({ include_archived: true })).toContain(c.id);
    expect(await ids({ q: "yeni", include_archived: true })).toEqual([c.id]);
    await expect(
      api.PATCH("/v1/customers/{customer_id}", { ...path, body: { name: "Y" } }),
    ).rejects.toMatchObject({ code: "CUSTOMER_ARCHIVED" });
    await unwrap(api.POST("/v1/customers/{customer_id}/restore", path));
    await unwrap(api.POST("/v1/customers/{customer_id}/restore", path));
    expect(await ids()).toContain(c.id);
  });

  it("history lists newest first with changed fields only", async () => {
    const api = await as("u1");
    const c = await unwrap(api.POST("/v1/customers", { body: NEW }));
    const path = { params: { path: { customer_id: c.id } } };
    await unwrap(
      api.PATCH("/v1/customers/{customer_id}", {
        ...path,
        body: { name: "Yeni MMC", contact_name: "Aysel" },
      }),
    );
    await unwrap(api.POST("/v1/customers/{customer_id}/archive", path));
    const h = await unwrap(api.GET("/v1/customers/{customer_id}/history", path));
    expect(h.items.map((e) => e.action)).toEqual(["archived", "updated", "created"]);
    expect(h.items[1]!.changes).toEqual([{ field: "contact_name", before: null, after: "Aysel" }]);
    assertSchema("CustomerHistoryEvent", h.items[0]);
  });

  it("preview counts open packages and invalidated approvals; saves nothing", async () => {
    const api = await as("u2");
    const slug = "c1";
    const open = mock.db.packages.filter(
      (p) => p.customer_id === slug && !p.deleted && !p.exports.length,
    );
    const sets = mock.db.customer(slug).requirement_sets.length;
    const r = await unwrap(
      api.POST("/v1/customers/{customer_id}/requirements/preview", {
        params: { path: { customer_id: id.customer(slug) } },
        body: {
          require_po: false,
          require_delivery: true,
          require_signature: true,
          tolerance: "0.05",
          effective_from: "2026-12-01",
        },
      }),
    );
    assertSchema("RequirementPreview", r);
    expect(r.affected_packages).toBeGreaterThanOrEqual(open.length > 0 ? 1 : 0);
    expect(r.approvals_invalidated).toBeLessThanOrEqual(r.affected_packages);
    expect(r.changes.map((c) => c.field)).toContain("require_po");
    expect(mock.db.customer(slug).requirement_sets.length).toBe(sets);
  });

  it("preview reports price_tolerance change; invalid value is rejected", async () => {
    const api = await as("u2");
    const path = { params: { path: { customer_id: id.customer("c1") } } };
    const cur = mock.db.customer("c1").requirement_sets.at(-1)!;
    const base = {
      require_po: cur.require_po,
      require_delivery: cur.require_delivery,
      require_signature: cur.require_signature,
      tolerance: cur.tolerance,
      effective_from: cur.effective_from,
    };
    const same = await unwrap(
      api.POST("/v1/customers/{customer_id}/requirements/preview", { ...path, body: base }),
    );
    expect(same.changes).toEqual([]);
    const r = await unwrap(
      api.POST("/v1/customers/{customer_id}/requirements/preview", {
        ...path,
        body: { ...base, price_tolerance: "0.05" },
      }),
    );
    assertSchema("RequirementPreview", r);
    expect(r.changes).toEqual([{ field: "price_tolerance", before: null, after: "0.05" }]);
    await expect(
      api.POST("/v1/customers/{customer_id}/requirements/preview", {
        ...path,
        body: { ...base, price_tolerance: "1.50" },
      }),
    ).rejects.toMatchObject({ code: "VALIDATION_ERROR" });
  });

  it("readonly gets 403 on writes", async () => {
    const api = await as("u5");
    await expect(api.POST("/v1/customers", { body: NEW })).rejects.toMatchObject({
      code: "FORBIDDEN",
    });
  });
});
