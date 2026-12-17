import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";

const read = (p: string) => readFileSync(new URL(p, import.meta.url), "utf8");
const prototype = read("../../../docs/product/prototype/prefly/design.css");
const tokens = read("../tokens.css");

// Custom properties declared directly inside the first `{ … }` after `start`.
function vars(css: string, start: number): Map<string, string> {
  const open = css.indexOf("{", start);
  const close = css.indexOf("}", open);
  const body = css.slice(open + 1, close).replace(/\/\*[\s\S]*?\*\//g, "");
  return new Map(
    [...body.matchAll(/(--[\w-]+)\s*:\s*([^;]+);/g)].map((m) => [
      m[1]!,
      m[2]!.trim().toLowerCase(),
    ]),
  );
}
const block = (css: string, marker: string) => {
  const at = css.indexOf(marker);
  if (at < 0) throw new Error(`marker not found: ${marker}`);
  return vars(css, marker.startsWith("@media") ? css.indexOf("{", at) + 1 : at);
};

// The prototype's names → ours. `#fff` is written out in full in tokens.css.
const MAPPED: Record<string, string> = {
  "--bg": "--bg",
  "--paper": "--surface",
  "--soft": "--surface-2",
  "--ink": "--text",
  "--dim": "--text-2",
  "--line": "--border",
  "--accent": "--brand-600",
  "--tint": "--brand-50",
  "--hover": "--hover",
  "--bad": "--danger",
  "--badbg": "--danger-bg",
  "--warn": "--warning",
  "--warnbg": "--warning-bg",
  "--blue": "--info",
  "--bluebg": "--info-bg",
};
const full = (v: string) => (v === "#fff" ? "#ffffff" : v);

const light = block(tokens, ":root {");
const dark = Object.fromEntries(block(tokens, ':root[data-theme="dark"] {'));

describe("tokens.css matches the Prefly prototype", () => {
  it("light values equal the prototype's :root", () => {
    const expected = block(prototype, ":root{");
    for (const [from, to] of Object.entries(MAPPED))
      expect(light.get(to), `${to} ← ${from}`).toBe(full(expected.get(from)!));
  });

  it("dark values equal the prototype's :root.dark, for data-theme and the OS preference", () => {
    const expected = block(prototype, ":root.dark{");
    for (const [from, to] of Object.entries(MAPPED))
      if (expected.has(from)) expect(dark[to], `${to} ← ${from}`).toBe(full(expected.get(from)!));
    const media = Object.fromEntries(block(tokens, "@media (prefers-color-scheme: dark)"));
    expect(media).toEqual(dark);
  });

  it("the navigation rail and primary button use the Prefly values", () => {
    expect(light.get("--nav-bg")).toBe("#122e2b");
    expect(light.get("--primary")).toBe("#096752");
    expect(light.get("--on-primary")).toBe("#ffffff");
  });

  it("an explicit light theme opts out of the OS dark preference", () => {
    expect(tokens).toContain(':root:not([data-theme="light"]) {');
  });
});

// WCAG 2.x relative luminance / contrast ratio
const channel = (c: number) => (c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4);
const luminance = (hex: string) => {
  const [r, g, b] = [1, 3, 5].map((i) => channel(parseInt(hex.slice(i, i + 2), 16) / 255));
  return 0.2126 * r! + 0.7152 * g! + 0.0722 * b!;
};
const contrast = (a: string, b: string) => {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (hi! + 0.05) / (lo! + 0.05);
};

// text token on the surface it is used on; 4.5 is WCAG AA for normal text
const PAIRS: [string, string][] = [
  ["--text", "--bg"],
  ["--text-2", "--bg"],
  ["--text-2", "--surface-3"],
  ["--text-3", "--surface"],
  ["--text-3", "--surface-3"],
  ["--brand-600", "--surface"],
  ["--brand-600", "--brand-50"],
  ["--brand-700", "--brand-50"], // the "brand" status tone
  ["--on-brand", "--brand-600"],
  ["--on-primary", "--primary"],
  ["--nav-text", "--nav-bg"],
  ["--success", "--success-bg"],
  ["--warning", "--warning-bg"],
  ["--danger", "--danger-bg"],
  ["--info", "--info-bg"],
  ["--neutral", "--neutral-bg"],
];

describe.each([
  ["light", (n: string) => light.get(n)!],
  ["dark", (n: string) => (dark[n] ?? light.get(n))!],
])("%s theme text contrast", (_name, get) => {
  it.each(PAIRS)("%s on %s is at least 4.5:1", (fg, bg) => {
    expect(contrast(get(fg), get(bg))).toBeGreaterThanOrEqual(4.5);
  });
});

describe("typography and focus", () => {
  it("Geist leads the font stack, with system fonts behind it", () => {
    const stack = light.get("--font")!;
    expect(stack.startsWith("var(--font-geist), geist,")).toBe(true);
    expect(stack).toContain("sans-serif");
  });

  it("the Geist variable font ships with its licence", () => {
    const woff2 = readFileSync(new URL("../fonts/Geist-Variable.woff2", import.meta.url));
    expect(woff2.subarray(0, 4).toString("latin1")).toBe("wOF2");
    expect(read("../fonts/Geist-LICENSE.txt")).toContain("SIL OPEN FONT LICENSE");
  });

  it("focus ring is 2px, offset 2px, and visible (3:1) in both themes", () => {
    expect([light.get("--focus-width"), light.get("--focus-offset")]).toEqual(["2px", "2px"]);
    for (const get of [(n: string) => light.get(n)!, (n: string) => (dark[n] ?? light.get(n))!])
      for (const bg of ["--bg", "--surface", "--surface-3"])
        expect(contrast(get("--brand-500"), get(bg))).toBeGreaterThanOrEqual(3);
  });
});
