import { unwrap } from "@payproof/api-client";
import { describe, expect, it } from "vitest";
import { as } from "./api";
import { assertSchema } from "./contract";

const files = (...names: string[]) => names.map((n) => new File(["%PDF-1.7"], n));
const multi = (body: { files: File[] }) => {
  const form = new FormData();
  for (const f of body.files) form.append("files", f);
  return form;
};

describe("intake handlers (B-39a)", () => {
  it("creates a session, scans files, lists and deletes them", async () => {
    const api = await as("u1");
    const s = await unwrap(api.POST("/v1/upload-sessions"));
    assertSchema("UploadSession", s);
    const path = { session_id: s.id };
    const added = await unwrap(
      api.POST("/v1/upload-sessions/{session_id}/files", {
        params: { path },
        body: { files: files("INV-1.pdf", "paket.zip", "x.exe") },
        bodySerializer: multi as never,
      }),
    );
    assertSchema("UploadSessionFileList", added);
    expect(added.items.map((f) => [f.status, f.reason])).toEqual([
      ["CLEAN", null],
      ["REJECTED", "ARCHIVE_NOT_SUPPORTED"],
      ["REJECTED", "UNSUPPORTED_TYPE"],
    ]);
    const listed = await unwrap(
      api.GET("/v1/upload-sessions/{session_id}/files", { params: { path } }),
    );
    expect(listed).toEqual(added);
    await unwrap(
      api.DELETE("/v1/upload-sessions/{session_id}/files/{file_id}", {
        params: { path: { ...path, file_id: added.items[0]!.id } },
      }),
    );
    const after = await unwrap(
      api.GET("/v1/upload-sessions/{session_id}/files", { params: { path } }),
    );
    expect(after.items).toHaveLength(2);
  });

  it("the auditor cannot start one; another member's session is 404", async () => {
    await expect((await as("u5")).POST("/v1/upload-sessions")).rejects.toMatchObject({
      code: "FORBIDDEN",
    });
    const s = await unwrap((await as("u1")).POST("/v1/upload-sessions"));
    await expect(
      (await as("u2")).GET("/v1/upload-sessions/{session_id}/files", {
        params: { path: { session_id: s.id } },
      }),
    ).rejects.toMatchObject({ code: "NOT_FOUND" });
  });
});
