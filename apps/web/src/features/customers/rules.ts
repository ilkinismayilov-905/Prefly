import type { Schemas } from "@payproof/api-client";

export type Rules = Pick<
  Schemas["RequirementSet"],
  "require_po" | "require_delivery" | "require_signature" | "tolerance"
> & {
  /** R-005 relative unit-price tolerance; absent/null = the price must match exactly. */
  price_tolerance?: string | null;
};

/** The price tolerance field: empty = exact match (null), otherwise the same 0.00–1.00 decimal. */
export function parsePriceTolerance(input: string): string | null | undefined {
  if (!input.trim()) return null;
  return parseTolerance(input) ?? undefined; // undefined: not a valid value
}

/**
 * R-009 rounding tolerance as typed ("0,05", "0.5", "1") → the API's decimal string ("0.05"),
 * or null outside 0.00–1.00 / more than two decimals. String arithmetic only: money is never a float.
 */
export function parseTolerance(input: string): string | null {
  const m = /^(\d+)(?:[.,](\d{1,2}))?$/.exec(input.trim());
  if (!m) return null;
  const units = Number(m[1]);
  const cents = (m[2] ?? "").padEnd(2, "0");
  if (units > 1 || (units === 1 && cents !== "00")) return null;
  return `${units}.${cents}`;
}

export const sameRules = (a: Rules, b: Rules) =>
  a.require_po === b.require_po &&
  a.require_delivery === b.require_delivery &&
  a.require_signature === b.require_signature &&
  a.tolerance === b.tolerance &&
  (a.price_tolerance ?? null) === (b.price_tolerance ?? null);

export const RULE_KEYS = [
  "require_po",
  "require_delivery",
  "require_signature",
  "tolerance",
  "price_tolerance",
] as const;
export type RuleKey = (typeof RULE_KEYS)[number];
export type RuleChange =
  | { key: Exclude<RuleKey, "tolerance">; from: boolean; to: boolean }
  | { key: "tolerance"; from: string; to: string }
  | { key: "price_tolerance"; from: string | null; to: string | null };

/** What a new version would change, field by field (also used between history versions). */
export function diffRules(from: Rules, to: Rules): RuleChange[] {
  const value = (r: Rules, k: RuleKey) => (k === "price_tolerance" ? (r[k] ?? null) : r[k]);
  return RULE_KEYS.filter((k) => value(from, k) !== value(to, k)).map(
    (key) => ({ key, from: value(from, key), to: value(to, key) }) as RuleChange,
  );
}

export type CoverageState = "checked" | "off" | "with_delivery";
export const COVERED_RULES = [
  "R-001",
  "R-002",
  "R-003",
  "R-004",
  "R-005",
  "R-006",
  "R-007",
  "R-008",
  "R-009",
] as const;

/**
 * Which checks a rule set switches on (docs/architecture/rules-engine.md). Only R-001, R-007 and
 * R-008 read the flags; R-008 is NOT_APPLICABLE when there is no delivery document, so without
 * `require_delivery` it runs only on packages that have one. R-009 always runs, with the tolerance.
 */
export function coverage(
  r: Rules,
): { rule: (typeof COVERED_RULES)[number]; state: CoverageState }[] {
  const of = (rule: string): CoverageState => {
    if (rule === "R-001") return r.require_po ? "checked" : "off";
    if (rule === "R-007") return r.require_delivery ? "checked" : "off";
    if (rule === "R-008")
      return !r.require_signature ? "off" : r.require_delivery ? "checked" : "with_delivery";
    return "checked";
  };
  return COVERED_RULES.map((rule) => ({ rule, state: of(rule) }));
}
