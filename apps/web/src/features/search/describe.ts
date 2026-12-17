import type { Schemas } from "@payproof/api-client";
import { formatDate } from "@payproof/api-client/format";
import { searchText } from "@payproof/api-client/i18n";

/** Row text for a package; id, version and customer keep same-numbered invoices apart. */
export function describePackage(p: Schemas["PackageListItem"]) {
  const detail = [
    p.customer.name,
    p.invoice_date ? formatDate(p.invoice_date) : null,
    searchText.version(p.version),
    p.po_ref ? searchText.poLabel(p.po_ref) : null,
    searchText.idLabel(p.id),
  ]
    .filter(Boolean)
    .join(" · ");
  return { title: p.invoice_number ?? searchText.processing, detail, key: p.id };
}

const fold = (s: string) =>
  s
    .toLowerCase()
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .replace(/ı/g, "i")
    .replace(/ə/g, "e");

export function matchCustomers<T extends { id: string; name: string }>(customers: T[], q: string) {
  const needle = fold(q.trim());
  return customers.filter((c) => fold(c.name).includes(needle)).slice(0, 5);
}
