import { unwrap } from "@payproof/api-client";
import { describe, expect, it } from "vitest";
import { as } from "./api";
import { assertSchema } from "./contract";

const multi = (body: { files: File[] }) => {
  const form = new FormData();
  for (const f of body.files) form.append("files", f);
  return form;
};

describe("intake classification handlers (B-39b, minimal)", () => {
  it("classifies by name, proposes one group per invoice and lets a person set a kind", async () => {
    const api = await as("u1");
    const s = await unwrap(api.POST("/v1/upload-sessions"));
    const path = { session_id: s.id };
    const names = ["INV-1.pdf", "INV-2.pdf", "PO-9.pdf", "scan.pdf"];
    await unwrap(
      api.POST("/v1/upload-sessions/{session_id}/files", {
        params: { path },
        body: { files: names.map((n) => new File(["%PDF-1.7"], n)) },
        bodySerializer: multi as never,
      }),
    );
    const p = await unwrap(
      api.POST("/v1/upload-sessions/{session_id}/classify", { params: { path } }),
    );
    assertSchema("UploadProposal", p);
    expect(p.files.map((f) => f.kind)).toEqual(["INVOICE", "INVOICE", "ORDER", "UNKNOWN"]);
    expect(p.files.every((f) => f.confidence === null)).toBe(true);
    expect(p.groups).toHaveLength(2); // never merged
    const scan = p.files[3]!.file_id;
    const after = await unwrap(
      api.PUT("/v1/upload-sessions/{session_id}/files/{file_id}/kind", {
        params: { path: { ...path, file_id: scan } },
        body: { kind: "ATTACHMENT" },
      }),
    );
    assertSchema("UploadProposal", after);
    expect(after.unassigned).toContainEqual({ file_id: scan, reason: "ATTACHMENT" });
    const got = await unwrap(
      api.GET("/v1/upload-sessions/{session_id}/proposal", { params: { path } }),
    );
    expect(got).toEqual(after);
    await expect(
      api.POST("/v1/upload-sessions/{session_id}/groups", {
        params: { path },
        body: { invoice_file_id: p.files[0]!.file_id, customer_id: scan, owner_id: scan },
      }),
    ).rejects.toMatchObject({ code: "VALIDATION_ERROR" });
  });
});
