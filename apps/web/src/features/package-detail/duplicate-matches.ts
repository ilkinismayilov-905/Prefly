import type { Schemas } from "@payproof/api-client";

/** `error.details.matches` of a failed create/upload job; anything else is no match list. */
export function matchesOf(details: unknown): Schemas["DuplicateMatch"][] {
  const list = (details as { matches?: unknown } | null | undefined)?.matches;
  return Array.isArray(list) ? (list as Schemas["DuplicateMatch"][]) : [];
}
