import { useSyncExternalStore } from "react";
import { THEME_KEY } from "./theme-init";

export const THEMES = ["system", "light", "dark"] as const;
export type ThemeChoice = (typeof THEMES)[number];

// The user's colour-scheme choice, kept per browser. "system" follows the OS: tokens.css reacts to
// prefers-color-scheme unless <html data-theme="light"> pins it, so only light/dark set the attribute.
const listeners = new Set<() => void>();
let chosen: ThemeChoice | undefined; // this page's choice, also when storage is blocked

export const isTheme = (value: unknown): value is ThemeChoice =>
  THEMES.includes(value as ThemeChoice);

function storedTheme(): ThemeChoice {
  if (chosen) return chosen;
  try {
    const value = localStorage.getItem(THEME_KEY);
    return isTheme(value) ? value : "system";
  } catch {
    return "system"; // storage blocked (private mode)
  }
}

/** Puts the choice on <html>; also used at startup to restore the saved one. */
export function applyTheme(choice: ThemeChoice, root: HTMLElement = document.documentElement) {
  if (choice === "system") delete root.dataset.theme;
  else root.dataset.theme = choice;
}

export function changeTheme(choice: ThemeChoice): void {
  chosen = choice;
  try {
    localStorage.setItem(THEME_KEY, choice);
  } catch {
    // not persisted; still applied for this page
  }
  applyTheme(choice);
  listeners.forEach((listener) => listener());
}

const subscribe = (listener: () => void) => {
  listeners.add(listener);
  return () => void listeners.delete(listener);
};

/** Current choice; server render and hydration always see "system". */
export const useTheme = (): ThemeChoice =>
  useSyncExternalStore(subscribe, storedTheme, () => "system");
