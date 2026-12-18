import { mockIds } from "@payproof/mocks";
import { act, waitFor } from "@testing-library/react";
import { beforeEach, expect, test } from "vitest";
import { setToken } from "@/lib/auth";
import { renderHookWithQuery } from "@/test/render";
import { matchesOf, useDismissDuplicates, useDuplicates } from "./duplicates";

beforeEach(() => setToken(`mock.${mockIds.user("u1")}`));
const PKG = mockIds.pkg("1042");

test("a package without twins has no matches and no dismissal", async () => {
  const { result } = renderHookWithQuery(() => useDuplicates(PKG));
  await waitFor(() => expect(result.current.isSuccess).toBe(true));
  expect(result.current.data).toEqual({ matches: [], dismissal: null });
});

test("dismissing writes the review into the cache; a short reason is a 422", async () => {
  const { result } = renderHookWithQuery(() => ({
    list: useDuplicates(PKG),
    dismiss: useDismissDuplicates(PKG),
  }));
  await waitFor(() => expect(result.current.list.isSuccess).toBe(true));
  await act(async () => {
    await expect(result.current.dismiss.mutateAsync({ reason: "qısa" })).rejects.toMatchObject({
      status: 422,
    });
  });
  await act(async () => {
    await result.current.dismiss.mutateAsync({ reason: "Fərqli xidmət dövrü üçündür" });
  });
  await waitFor(() =>
    expect(result.current.list.data?.dismissal?.reason).toBe("Fərqli xidmət dövrü üçündür"),
  );
});

test("matchesOf tolerates missing or malformed details", () => {
  expect(matchesOf(undefined)).toEqual([]);
  expect(matchesOf({ matches: "x" })).toEqual([]);
  expect(matchesOf({ matches: [{ hard: true }] })).toHaveLength(1);
});
