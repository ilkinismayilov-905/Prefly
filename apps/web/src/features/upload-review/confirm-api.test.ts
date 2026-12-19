import type { Schemas } from "@payproof/api-client";
import { mockIds } from "@payproof/mocks";
import { http, HttpResponse } from "msw";
import { server } from "@payproof/mocks/node";
import { expect, test } from "vitest";
import { confirmGroup, defaultChoice, missingForCreate } from "./confirm-api";

const group = (over: Partial<Schemas["UploadProposedGroup"]> = {}) => ({
  invoice_file_id: "i1",
  links: [],
  invoice_number: null,
  po_number: null,
  invoice_date: null,
  customer_id: null,
  customer_candidates: [],
  rule_set_version: null,
  missing: [],
  package_id: null,
  ...over,
});

test("only evidence prefills: a proposed customer and a single linked order", () => {
  expect(defaultChoice(group(), "u1")).toEqual({
    customer: "",
    owner: "u1",
    order: "",
    delivery: "",
  });
  const links = [
    { file_id: "o1", kind: "ORDER" as const, reason: "PO_NUMBER" as const },
    { file_id: "o2", kind: "ORDER" as const, reason: "AI_SUGGESTION" as const },
    { file_id: "d1", kind: "DELIVERY_NOTE" as const, reason: "PO_NUMBER" as const },
  ];
  expect(defaultChoice(group({ customer_id: "c1", links }), "u1")).toMatchObject({
    customer: "c1",
    order: "", // two candidate orders: the person chooses
    delivery: "d1",
  });
});

test("creation lacks the customer and the responsible until chosen", () => {
  expect(missingForCreate({ customer: "", owner: "" })).toEqual(["customer", "owner"]);
  expect(missingForCreate({ customer: "c", owner: "" })).toEqual(["owner"]);
  expect(missingForCreate({ customer: "c", owner: "u" })).toEqual([]);
});

const choice = {
  customer: mockIds.customer("c1"),
  owner: mockIds.user("u1"),
  order: "",
  delivery: "",
};

test("202 is created; 409 ALREADY_CONFIRMED is a result, other errors stay errors", async () => {
  const groups = "*/v1/upload-sessions/:id/groups";
  server.use(
    http.post(groups, () => HttpResponse.json({ job_id: "j1", package_id: "p1" }, { status: 202 })),
  );
  expect(await confirmGroup("s", "i1", choice)).toEqual({
    state: "created",
    accepted: { job_id: "j1", package_id: "p1" },
  });
  server.use(
    http.post(groups, () =>
      HttpResponse.json(
        {
          error: {
            code: "VERSION_CONFLICT",
            message: "x",
            details: { reason: "ALREADY_CONFIRMED" },
          },
        },
        { status: 409 },
      ),
    ),
  );
  expect(await confirmGroup("s", "i1", choice)).toEqual({ state: "already" });
  server.use(
    http.post(groups, () =>
      HttpResponse.json(
        { error: { code: "VERSION_CONFLICT", message: "x", details: {} } },
        { status: 409 },
      ),
    ),
  );
  await expect(confirmGroup("s", "i1", choice)).rejects.toMatchObject({ status: 409 });
});
