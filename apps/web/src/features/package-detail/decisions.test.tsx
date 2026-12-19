import { mockIds } from "@payproof/mocks";
import { unwrap } from "@payproof/api-client";
import { act, waitFor } from "@testing-library/react";
import { beforeEach, expect, test } from "vitest";
import { api } from "@/lib/api";
import { setToken } from "@/lib/auth";
import { renderHookWithQuery, testQueryClient } from "@/test/render";
import { useDecisions, useRejectPackage, useReturnForRevision } from "./decisions";

const PKG = mockIds.pkg("pkg_1038");
beforeEach(() => setToken(`mock.${mockIds.user("u2")}`));

const current = () =>
  unwrap(api.GET("/v1/packages/{package_id}", { params: { path: { package_id: PKG } } }));

test("the journal loads (the mock keeps approvals only)", async () => {
  const { result } = renderHookWithQuery(() => useDecisions(PKG), testQueryClient());
  await waitFor(() => expect(result.current.data).toBeDefined());
  expect(Array.isArray(result.current.data)).toBe(true);
});

test("reject with a stale version answers 409 VERSION_CONFLICT (nothing is decided)", async () => {
  const pkg = await current();
  const { result } = renderHookWithQuery(() => useRejectPackage(PKG), testQueryClient());
  const error = await act(() =>
    result.current
      .mutateAsync({
        expected_version: pkg.version + 5,
        expected_requirement_set_version: pkg.requirement_set.version,
        reason: "Qiymət fərqi",
      })
      .catch((e: unknown) => e),
  );
  expect(error).toMatchObject({ status: 409, code: "VERSION_CONFLICT" });
});

test("return sends reason, responsible, work and due date as one bound request", async () => {
  const pkg = await current();
  const { result } = renderHookWithQuery(() => useReturnForRevision(PKG), testQueryClient());
  const error = await act(() =>
    result.current
      .mutateAsync({
        expected_version: pkg.version,
        expected_requirement_set_version: pkg.requirement_set.version,
        reason: "Çatdırılma aktı yoxdur",
        responsible_user_id: mockIds.user("u1"),
        required_work: "Aktı yükləyin",
        due_date: "2099-01-01",
      })
      .catch((e: unknown) => e),
  );
  // the mock does not journal decisions yet: it reaches the server-side readiness answer
  expect(error).toMatchObject({ status: 409, code: "PACKAGE_NOT_READY" });
});
