import type { Schemas } from "@payproof/api-client";
import { documentRef as t } from "@payproof/api-client/i18n";
import { sourceOf } from "./review";

type Pkg = Schemas["PackageDetail"];

/**
 * The concrete PO or delivery note a document version is: "PO-381", "Təhvil № TS-77". Falls back
 * to the file name when the number was not read or cannot be told apart (never invents one).
 */
export function documentRef(pkg: Pkg, versionId: string): string | undefined {
  const src = sourceOf(pkg, versionId);
  if (!src) return undefined;
  const { doc, version } = src;
  if (doc.type === "delivery") {
    const note = pkg.fields.find(
      (f) => f.document_version_id === versionId && f.field_path === "delivery.note_number",
    );
    const no = note?.value ?? note?.raw_value;
    return no ? t.note(no) : version.file_name;
  }
  if (doc.type === "order") {
    const orders = pkg.link.orders ?? [];
    // a single linked order is unambiguous; with several, the file name tells them apart
    const po = orders.length > 1 ? undefined : (pkg.link.order_po ?? orders[0]?.po_number);
    return po ?? version.file_name;
  }
  return undefined;
}

/** Numbers of every delivery note of the package (for the split warning). */
export const deliveryRefs = (pkg: Pkg): string[] =>
  pkg.documents
    .filter((d) => d.type === "delivery")
    .map((d) => documentRef(pkg, d.current.id))
    .filter((x): x is string => Boolean(x));
