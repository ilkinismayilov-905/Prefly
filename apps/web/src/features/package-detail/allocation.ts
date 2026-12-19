import type { Schemas } from "@payproof/api-client";

type Line = Schemas["AllocationLine"];

/** Exact thousandths of a 3-digit quantity string; comparison only, never shown or sent back. */
function units(q: string): bigint {
  if (!/^-?\d+\.\d{3}$/.test(q)) throw new Error(`not a quantity string: ${JSON.stringify(q)}`);
  return BigInt(q.replace(".", ""));
}

/** More allocated than the order still allows (the server's `remaining` went below zero). */
export const isOverAllocated = (l: Line): boolean => units(l.remaining) < 0n;

/**
 * Contradictory split: with what other packages already invoiced, this package bills more than
 * was received (the delivery notes do not cover the invoice).
 */
export const exceedsReceived = (l: Line): boolean =>
  units(l.previously_invoiced) + units(l.currently_allocated) > units(l.received);
