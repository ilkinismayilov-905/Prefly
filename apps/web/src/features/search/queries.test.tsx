import { mockIds } from "@payproof/mocks";
import { waitFor } from "@testing-library/react";
import { beforeEach, expect, test } from "vitest";
import { setToken } from "@/lib/auth";
import { renderHookWithQuery } from "@/test/render";
import { useSearch } from "./queries";

beforeEach(() => setToken(`mock.${mockIds.user("u1")}`));

test("one character does not fetch", () => {
  const { result } = renderHookWithQuery(() => useSearch("I"));
  expect(result.current.isPending).toBe(false);
  expect(result.current.packages).toEqual([]);
});

test("invoice number returns the package", async () => {
  const { result } = renderHookWithQuery(() => useSearch("INV-1042"));
  await waitFor(() => expect(result.current.packages).toHaveLength(1));
  expect(result.current.packages[0]!.invoice_number).toBe("INV-1042");
});
