import type { Schemas } from "@payproof/api-client";

type Pkg = Schemas["PackageDetail"];
type Check = Schemas["CheckResult"];
type Row = Schemas["ComparisonRow"];
type Evidence = Schemas["Evidence"];

/** Primary blockers first (FAIL before UNKNOWN), then cascade results, then the rest. */
export function groupChecks(pkg: Pkg) {
  const blocking = (c: Check) => c.outcome === "FAIL" || c.outcome === "UNKNOWN";
  return {
    issues: pkg.checks
      .filter((c) => blocking(c) && !c.cascade)
      .sort((a, b) => Number(a.outcome === "UNKNOWN") - Number(b.outcome === "UNKNOWN")),
    cascade: pkg.checks.filter((c) => c.cascade),
    rest: pkg.checks.filter((c) => !blocking(c) && !c.cascade),
  };
}

// Which comparison rows a rule reads (docs/architecture/rules-engine.md). R-007/R-008 are about a
// document and its signature, not a field: no row.
const RULE_ROWS: Partial<Record<string, (key: string) => boolean>> = {
  "R-001": (k) => k === "po_ref",
  "R-002": (k) => k === "po_ref",
  "R-003": (k) => k === "customer",
  "R-004": (k) => k === "currency" || /\.qty$/.test(k),
  "R-005": (k) => /\.unit_price$/.test(k),
  "R-006": (k) => /\.qty$/.test(k),
  "R-009": (k) => k === "total",
};

const sameEvidence = (a: Evidence | null, b: Evidence) =>
  !!a &&
  a.document_version_id === b.document_version_id &&
  a.page === b.page &&
  a.quote === b.quote;
const flagged = (r: Row) =>
  [r.invoice, r.order, r.delivery].some((c) => c.state === "mismatch" || c.state === "unknown");
const cited = (r: Row, check: Check) =>
  [r.invoice, r.order, r.delivery].some((c) =>
    check.evidence.some((e) => sameEvidence(c.evidence, e)),
  );

/**
 * The comparison rows a check is about, so the disputed values of every document sit together:
 * the rule's rows that are flagged, else those its evidence cites, else none. Values are never
 * derived here — they are the comparison cells the server sent.
 */
export function rowsForCheck(pkg: Pkg, check: Check): Row[] {
  const reads = RULE_ROWS[check.rule_id];
  if (!reads) return [];
  const rows = pkg.comparison.rows.filter((r) => reads(r.key));
  const bad = rows.filter(flagged);
  if (bad.length) return bad;
  return rows.filter((r) => cited(r, check));
}

/** The document version an evidence points at, and whether it is the current one. */
export function sourceOf(pkg: Pkg, versionId: string) {
  for (const doc of pkg.documents) {
    if (doc.current.id === versionId) return { doc, version: doc.current, current: true };
    const old = doc.history.find((v) => v.id === versionId);
    if (old) return { doc, version: old, current: false };
  }
  return undefined;
}

/** Every distinct quote the system read from one page of one document version. */
export function pageQuotes(pkg: Pkg, versionId: string, page: number): string[] {
  const all = [
    ...pkg.fields.map((f) => f.evidence),
    ...pkg.checks.flatMap((c) => c.evidence),
    ...pkg.comparison.rows.flatMap((r) => [r.invoice, r.order, r.delivery].map((c) => c.evidence)),
  ];
  return [
    ...new Set(
      all
        .filter((e) => e?.document_version_id === versionId && e.page === page && e.quote)
        .map((e) => e!.quote),
    ),
  ];
}

/** `data.line_difference` and other server-computed money values (never computed here). */
export function computedDifference(check: Check): Schemas["Money"] | null {
  const d = check.data.line_difference as Partial<Schemas["Money"]> | undefined;
  return d && typeof d.amount === "string" && (d.currency === "AZN" || d.currency === "USD")
    ? { amount: d.amount, currency: d.currency }
    : null;
}
