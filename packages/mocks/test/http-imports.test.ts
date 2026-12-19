import { unwrap } from "@payproof/api-client";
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

  it("is for package editors only", async () => {
    await expect((await as("u5")).GET("/v1/import-batches")).rejects.toMatchObject({
      code: "FORBIDDEN",
    });
  });
});
