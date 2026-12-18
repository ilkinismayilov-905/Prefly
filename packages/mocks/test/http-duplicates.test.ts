import { unwrap } from "@payproof/api-client";
import { describe, expect, it } from "vitest";
import { as, mock, pkgId } from "./api";
import { assertSchema } from "./contract";

const path = { package_id: pkgId(1042) };
const REASON = "Fərqli xidmət dövrü üçündür";

describe("duplicate review handlers", () => {
  it("matches the contract and a package without twins has no matches", async () => {
    const review = await unwrap(
      (await as("u1")).GET("/v1/packages/{package_id}/duplicates", { params: { path } }),
    );
    assertSchema("DuplicateReview", review);
    expect(review.dismissal).toBeNull();
  });

  it("a short reason is 422 and an operator may dismiss a soft match idempotently", async () => {
    const api = await as("u1");
    const dismiss = (reason: string) =>
      api.POST("/v1/packages/{package_id}/duplicates/dismiss", {
        params: { path },
        body: { reason },
      });
    await expect(dismiss("qısa")).rejects.toMatchObject({ status: 422 });
    const before = mock.db.audit.length;
    const first = await unwrap(dismiss(REASON));
    assertSchema("DuplicateReview", first);
    expect(first.dismissal?.reason).toBe(REASON);
    await unwrap(dismiss(REASON));
    expect(mock.db.audit.length).toBe(before + 1);
  });

  it("a hard match cannot be dismissed (409 DUPLICATE_INVOICE)", async () => {
    const p = mock.db.packages.find((x) => x.invoice_number === "INV-1042")!;
    const twin = structuredClone(p);
    Object.assign(twin, { id: "9999", invoice_number: "inv 1042" });
    mock.db.packages.push(twin);
    const api = await as("u1");
    await expect(
      api.POST("/v1/packages/{package_id}/duplicates/dismiss", {
        params: { path },
        body: { reason: REASON },
      }),
    ).rejects.toMatchObject({ code: "DUPLICATE_INVOICE", status: 409 });
  });
});
