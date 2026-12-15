import { expect, test } from "vitest";
import { coverage, diffRules, parseTolerance, sameRules } from "./rules";

test("tolerance: comma or dot, 0.00–1.00, two decimals as a string (never a float)", () => {
  expect(parseTolerance("0,05")).toBe("0.05");
  expect(parseTolerance("0.5")).toBe("0.50");
  expect(parseTolerance("1")).toBe("1.00");
  expect(parseTolerance(" 0 ")).toBe("0.00");
  expect(parseTolerance("1,01")).toBeNull(); // a wide tolerance would hide real differences
  expect(parseTolerance("0.005")).toBeNull();
  expect(parseTolerance("-0.1")).toBeNull();
  expect(parseTolerance("abc")).toBeNull();
});

const cur = {
  require_po: true,
  require_delivery: true,
  require_signature: false,
  tolerance: "0.01",
};

test("nothing changed → no new version", () => {
  expect(sameRules(cur, { ...cur })).toBe(true);
  expect(sameRules(cur, { ...cur, require_signature: true })).toBe(false);
  expect(sameRules(cur, { ...cur, tolerance: "0.02" })).toBe(false);
});

test("coverage follows the rules engine: only R-001, R-007 and R-008 depend on the set", () => {
  const states = (r: typeof cur) => Object.fromEntries(coverage(r).map((c) => [c.rule, c.state]));
  expect(states(cur)).toEqual({
    "R-001": "checked",
    "R-002": "checked",
    "R-003": "checked",
    "R-004": "checked",
    "R-005": "checked",
    "R-006": "checked",
    "R-007": "checked",
    "R-008": "off",
    "R-009": "checked",
  });
  const loose = { ...cur, require_po: false, require_delivery: false, require_signature: true };
  expect(states(loose)).toMatchObject({
    "R-001": "off",
    "R-007": "off",
    // R-008 is NOT_APPLICABLE without a delivery document, so it applies only when one is there
    "R-008": "with_delivery",
  });
  expect(states({ ...loose, require_delivery: true })["R-008"]).toBe("checked");
});

test("a diff lists only what changed, in a fixed order", () => {
  expect(diffRules(cur, cur)).toEqual([]);
  expect(diffRules(cur, { ...cur, tolerance: "0.05", require_po: false })).toEqual([
    { key: "require_po", from: true, to: false },
    { key: "tolerance", from: "0.01", to: "0.05" },
  ]);
});
