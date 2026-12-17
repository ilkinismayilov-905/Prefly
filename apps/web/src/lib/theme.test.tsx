import { act, renderHook } from "@testing-library/react";
import { afterEach, beforeEach, expect, test } from "vitest";
import { applyTheme, changeTheme, useTheme } from "./theme";
import { THEME_INIT_SCRIPT, THEME_KEY } from "./theme-init";

beforeEach(() => {
  localStorage.clear();
  delete document.documentElement.dataset.theme;
});
afterEach(() => act(() => changeTheme("system")));

test("defaults to the OS (no attribute) and ignores a stored value it does not know", () => {
  localStorage.setItem(THEME_KEY, "sepia");
  const { result } = renderHook(() => useTheme());
  expect(result.current).toBe("system");
  expect(document.documentElement.dataset.theme).toBeUndefined();
});

test("light and dark pin the theme on <html>, are saved, and system hands control back to the OS", () => {
  const { result } = renderHook(() => useTheme());
  act(() => changeTheme("dark"));
  expect(result.current).toBe("dark");
  expect(document.documentElement.dataset.theme).toBe("dark");
  expect(localStorage.getItem(THEME_KEY)).toBe("dark");
  act(() => changeTheme("light"));
  expect(document.documentElement.dataset.theme).toBe("light");
  act(() => changeTheme("system"));
  expect(document.documentElement.dataset.theme).toBeUndefined();
  expect(localStorage.getItem(THEME_KEY)).toBe("system");
});

test("the head script restores a saved light/dark choice before paint, and nothing for system", () => {
  localStorage.setItem(THEME_KEY, "dark");
  new Function(THEME_INIT_SCRIPT)();
  expect(document.documentElement.dataset.theme).toBe("dark");
  applyTheme("system");
  localStorage.setItem(THEME_KEY, "system");
  new Function(THEME_INIT_SCRIPT)();
  expect(document.documentElement.dataset.theme).toBeUndefined();
});
