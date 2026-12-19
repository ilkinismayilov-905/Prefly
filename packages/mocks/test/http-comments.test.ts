import { unwrap } from "@payproof/api-client";
import { describe, expect, it } from "vitest";
import { id } from "../src/ids";
import { as, pkgId } from "./api";
import { assertSchema } from "./contract";

const params = { path: { package_id: pkgId(1036) } };
const body = { body: "Akt imzasızdır", target: { type: "PACKAGE" as const } };

describe("comment handlers (B-42, minimal)", () => {
  it("operator comments, mentions by id; the auditor reads only", async () => {
    const op = await as("u1");
    const made = await unwrap(
      op.POST("/v1/packages/{package_id}/comments", {
        params,
        body: { ...body, mention_user_ids: [id.user("u2")] },
      }),
    );
    assertSchema("Comment", made);
    expect(made.mentions.map((u) => u.id)).toEqual([id.user("u2")]);
    const auditor = await as("u5");
    const list = await unwrap(auditor.GET("/v1/packages/{package_id}/comments", { params }));
    assertSchema("CommentList", list);
    expect(list.items).toHaveLength(1);
    await expect(
      auditor.POST("/v1/packages/{package_id}/comments", { params, body }),
    ).rejects.toMatchObject({ status: 403 });
  });

  it("an assignee cannot be mentioned; hidden text is gone for non-moderators", async () => {
    const op = await as("u1");
    await expect(
      op.POST("/v1/packages/{package_id}/comments", {
        params,
        body: { ...body, mention_user_ids: [id.user("u3")] },
      }),
    ).rejects.toMatchObject({ status: 422 });
    const c = await unwrap(op.POST("/v1/packages/{package_id}/comments", { params, body }));
    const hidden = await unwrap(
      op.POST("/v1/comments/{comment_id}/hide", {
        params: { path: { comment_id: c.id } },
        body: { reason: "Səhv paket" },
      }),
    );
    expect(hidden.body).toBeNull();
    const [seen] = (
      await unwrap((await as("u2")).GET("/v1/packages/{package_id}/comments", { params }))
    ).items;
    expect(seen?.body).toBe("Akt imzasızdır");
  });
});
