import { unwrap } from "@payproof/api-client";
import { describe, expect, it } from "vitest";
import { as, pkgId } from "./api";
import { assertSchema } from "./contract";

const path = (n: number) => ({ path: { package_id: pkgId(n) } });

describe("decision handlers (B-38a, minimal)", () => {
  it("history lists approvals as APPROVE entries in the contract shape", async () => {
    const list = await unwrap(
      (await as("u5")).GET("/v1/packages/{package_id}/decisions", { params: path(1035) }),
    );
    assertSchema("DecisionList", list);
    expect(list.items.map((d) => d.kind)).toContain("APPROVE");
  });

  it("operator cannot reject; approver gets the version checks, then 409", async () => {
    const body = {
      expected_version: 1,
      expected_requirement_set_version: 2,
      reason: "Rədd edilir",
    };
    await expect(
      (await as("u1")).POST("/v1/packages/{package_id}/reject", { params: path(1038), body }),
    ).rejects.toMatchObject({ status: 403 });
    const api = await as("u2");
    await expect(
      api.POST("/v1/packages/{package_id}/reject", {
        params: path(1038),
        body: { ...body, expected_version: 2 },
      }),
    ).rejects.toMatchObject({ code: "VERSION_CONFLICT" });
    await expect(
      api.POST("/v1/packages/{package_id}/reject", { params: path(1038), body }),
    ).rejects.toMatchObject({ code: "PACKAGE_NOT_READY" });
  });

  it("resubmit without an open return → 409 PACKAGE_NOT_READY", async () => {
    await expect(
      (await as("u1")).POST("/v1/packages/{package_id}/resubmit", {
        params: path(1038),
        body: { expected_version: 1 },
      }),
    ).rejects.toMatchObject({ code: "PACKAGE_NOT_READY" });
  });
});
