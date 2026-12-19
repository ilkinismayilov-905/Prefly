import { unwrap, type Schemas } from "@payproof/api-client";
import { describe, expect, it } from "vitest";
import { as } from "./api";
import { assertSchema } from "./contract";

const multi = (body: { customer_id: string; owner_id: string; files: File[] }) => {
  const form = new FormData();
  form.append("customer_id", body.customer_id);
  form.append("owner_id", body.owner_id);
  for (const f of body.files) form.append("files", f);
  return form;
};
const IDS = {
  customer_id: "0193a000-0000-7000-8001-000000000002",
  owner_id: "0193a000-0000-7000-8000-000000000001",
};

describe("import handlers (B-40a)", () => {
  it("creates a batch, lists and reads it — matching the contract", async () => {
    const api = await as("u1");
    const files = ["INV-1.pdf", "paket.zip", "x.exe"].map((n) => new File(["%PDF-1.7"], n));
    const batch = await unwrap(
      api.POST("/v1/import-batches", {
        body: { ...IDS, files } as never,
        bodySerializer: multi as never,
      }),
    );
    assertSchema("ImportBatch", batch);
    expect(batch.items.map((i) => [i.status, i.reason])).toEqual([
      ["QUEUED", null],
      ["FAILED", "ARCHIVE_NOT_SUPPORTED"],
      ["FAILED", "UNSUPPORTED_TYPE"],
    ]);
    const { state, progress, id } = batch.batch;
    expect([state, progress.total, progress.done]).toEqual(["PROCESSING", 3, 2]);
    const list = await unwrap(api.GET("/v1/import-batches"));
    assertSchema("ImportBatchList", list);
    expect(list.items).toEqual([batch.batch]);
    const one = await unwrap(
      api.GET("/v1/import-batches/{batch_id}", { params: { path: { batch_id: id } } }),
    );
    expect(one).toEqual(batch);
  });

  it("cancels unstarted items, retries nothing and reports the problems (B-40b)", async () => {
    const api = await as("u1");
    const files = ["INV-2.pdf", "=cmd.exe"].map((n) => new File(["%PDF-1.7"], n));
    const created = await unwrap(
      api.POST("/v1/import-batches", {
        body: { ...IDS, files } as never,
        bodySerializer: multi as never,
      }),
    );
    const path = { batch_id: created.batch.id };
    const retried = await unwrap(
      api.POST("/v1/import-batches/{batch_id}/retry-failed", { params: { path } }),
    );
    expect(retried).toEqual(created); // a refused file stays refused
    const cancelled = await unwrap(
      api.POST("/v1/import-batches/{batch_id}/cancel-unstarted", { params: { path } }),
    );
    assertSchema("ImportBatch", cancelled);
    expect(cancelled.items.map((i) => i.status)).toEqual(["CANCELLED", "FAILED"]);
    // 200 is JSON or CSV (format=csv); this call is JSON
    const report = (await unwrap(
      api.GET("/v1/import-batches/{batch_id}/error-report", { params: { path } }),
    )) as Schemas["ImportErrorReport"];
    assertSchema("ImportErrorReport", report);
    expect(report.items.map((r) => [r.kind, r.retriable])).toEqual([
      ["CANCELLED", false],
      ["FILE_REFUSED", false],
    ]);
    const { data, response } = await api.GET("/v1/import-batches/{batch_id}/error-report", {
      params: { path, query: { format: "csv" } },
      parseAs: "text",
    });
    expect(response.headers.get("Content-Type")).toMatch(/^text\/csv/);
    expect(String(data)).toContain(`"'=cmd.exe"`); // never a formula
  });

  it("is for package editors only", async () => {
    await expect((await as("u5")).GET("/v1/import-batches")).rejects.toMatchObject({
      code: "FORBIDDEN",
    });
  });
});
