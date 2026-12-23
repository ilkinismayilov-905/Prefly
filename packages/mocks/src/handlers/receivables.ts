// Receivables (B-45a), minimal mock: the demo has no ledger, so GET returns an UNPAID balance
// derived from the package total when EXPORTED (404 otherwise), and the writes check the
// server's permission first, then answer 404 (shortcut: no ledger is stored).
import { http } from "msw";
import { currentUser, json, notFound, packageOf, requirePermission, route, type Ctx } from "./http";

const FIXED_DUE_DATE = "2026-06-30";

function formatTwoDecimals(raw: string): string {
  const trimmed = raw.trim();
  if (!/^-?\d+(\.\d+)?$/.test(trimmed)) return "0.00";
  const [whole, frac = ""] = trimmed.split(".");
  return `${whole}.${frac.padEnd(2, "0").slice(0, 2)}`;
}

export const receivableHandlers = (ctx: Ctx) => [
  http.get(
    "*/v1/packages/:package_id/receivable",
    route(ctx, ({ request, params }, db) => {
      currentUser(db, request);
      const pkg = packageOf(db, params.package_id);
      const isExported =
        !pkg.processing &&
        (pkg.exports.some((e) => e.package_version === pkg.version) ||
          pkg.last_status === "EXPORTED");
      if (!isExported) throw notFound();

      const hasTotal = typeof pkg.invoice?.total === "string" && pkg.invoice.total.trim() !== "";
      const money = hasTotal
        ? { amount: formatTwoDecimals(pkg.invoice.total), currency: pkg.currency ?? "AZN" }
        : { amount: "0.00", currency: "AZN" as const };

      return json({
        amount: { ...money },
        balance: { ...money },
        paid_state: "UNPAID",
        due_date: FIXED_DUE_DATE,
        overdue_days: null,
      });
    }),
  ),
  http.post(
    "*/v1/packages/:package_id/receivable/payments",
    route(ctx, ({ request }, db) => {
      requirePermission(currentUser(db, request), "MANAGE_RECEIVABLES");
      throw notFound();
    }),
  ),
  http.post(
    "*/v1/receivable-entries/:entry_id/reverse",
    route(ctx, ({ request }, db) => {
      requirePermission(currentUser(db, request), "MANAGE_RECEIVABLES");
      throw notFound();
    }),
  ),
];
