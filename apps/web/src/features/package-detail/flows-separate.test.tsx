import { mockIds } from "@payproof/mocks";
import { server } from "@payproof/mocks/node";
import { act, waitFor } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { beforeEach, expect, test } from "vitest";
import { setToken } from "@/lib/auth";
import { renderHookWithQuery, testQueryClient } from "@/test/render";
import { useConfirmMatch, useCorrectField, useReviewSignature } from "./mutations";
import { usePackage, usePackageAudit } from "./queries";

beforeEach(() => setToken(`mock.${mockIds.user("u1")}`));
const PKG = mockIds.pkg("pkg_1042");

/** Every write the page sends while `run` executes, as "METHOD /path". */
async function writes(
  run: (pkg: NonNullable<ReturnType<typeof usePackage>["data"]>) => Promise<unknown>,
) {
  const client = testQueryClient();
  const detail = renderHookWithQuery(() => usePackage(PKG), client);
  await waitFor(() => expect(detail.result.current.data).toBeDefined());
  const seen: string[] = [];
  const log = ({ request }: { request: Request }) => {
    if (request.method !== "GET") seen.push(`${request.method} ${new URL(request.url).pathname}`);
  };
  server.events.on("request:start", log);
  try {
    await run(detail.result.current.data!);
  } finally {
    server.events.removeListener("request:start", log);
  }
  return seen;
}

test("signature review, PO link and field correction are separate writes to separate endpoints", async () => {
  const signature = await writes(async (pkg) => {
    // the seed package has no delivery note to review: only the endpoint that is called matters
    server.use(
      http.post("*/v1/packages/:package_id/signature-review", () => HttpResponse.json(pkg)),
    );
    const { result } = renderHookWithQuery(() => useReviewSignature(PKG));
    await act(() => result.current.mutateAsync({ expected_version: pkg.version }));
  });
  expect(signature).toEqual([`POST /v1/packages/${PKG}/signature-review`]);

  const match = await writes(async (pkg) => {
    const { result } = renderHookWithQuery(() => useConfirmMatch(PKG));
    await act(() =>
      result.current.mutateAsync({
        order_id: pkg.link.candidates[0]!.order_id,
        expected_version: pkg.version,
      }),
    );
  });
  expect(match).toEqual([`POST /v1/packages/${PKG}/matches`]);

  const correction = await writes(async (pkg) => {
    const { result } = renderHookWithQuery(() => useCorrectField(PKG));
    const field = pkg.fields.find((f) => f.field_path === "invoice.po_ref")!;
    await act(() =>
      result.current.mutateAsync({
        fieldId: field.id,
        value: "PO-382",
        reason: "Sənəddən yoxlandı.",
        expected_version: pkg.version,
      }),
    );
  });
  expect(correction).toHaveLength(1);
  expect(correction[0]).toMatch(/^PATCH \/v1\/fields\/[0-9a-f-]{36}$/);
});

test("one change reads the same everywhere: the new version, its audit event and the detail agree", async () => {
  const client = testQueryClient();
  const detail = renderHookWithQuery(() => usePackage(PKG), client);
  await waitFor(() => expect(detail.result.current.data).toBeDefined());
  const before = detail.result.current.data!;
  const { result } = renderHookWithQuery(() => useConfirmMatch(PKG), client);
  const next = await act(() =>
    result.current.mutateAsync({
      order_id: before.link.candidates[0]!.order_id,
      expected_version: before.version,
    }),
  );

  const audit = renderHookWithQuery(() => usePackageAudit(PKG), client);
  await waitFor(() => expect(audit.result.current.data).toBeDefined());
  const events = audit.result.current.data!;
  expect(next.version).toBe(before.version + 1);
  // the newest audit event belongs to the version the detail now shows, never an older one
  expect(Math.max(...events.map((e) => e.package_version ?? 0))).toBe(next.version);
  expect(client.getQueryData(["packages", "detail", PKG])).toMatchObject({ version: next.version });
});
