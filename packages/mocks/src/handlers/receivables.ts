// Receivables (B-45a), minimal mock: the demo has no ledger, so GET returns an UNPAID balance
// derived from the package total when EXPORTED (404 otherwise), and the writes check the
// server's permission first, then answer 404 (shortcut: no ledger is stored).
import type { Schemas } from "@payproof/api-client";
import { http, HttpResponse } from "msw";
import { customerRef, pkgRef } from "../views/records";
import { live } from "../views/overview";
import {
  currentUser,
  json,
  notFound,
  packageOf,
  page,
  requirePermission,
  route,
  type Ctx,
} from "./http";

const FIXED_DUE_DATE = "2026-06-30";

function formatTwoDecimals(raw: string): string {
  const trimmed = raw.trim();
  if (!/^-?\d+(\.\d+)?$/.test(trimmed)) return "0.00";
  const [whole, frac = ""] = trimmed.split(".");
  return `${whole}.${frac.padEnd(2, "0").slice(0, 2)}`;
}

const isExported = (p: ReturnType<typeof live>[number]) =>
  !p.processing &&
  (p.exports.some((e) => e.package_version === p.version) || p.last_status === "EXPORTED");

export const receivableHandlers = (ctx: Ctx) => [
  http.get(
    "*/v1/receivables",
    route(ctx, ({ request }, db) => {
      currentUser(db, request);
      const url = new URL(request.url);
      const q = url.searchParams;
      const from = q.get("from");
      const to = q.get("to");
      const rows: Schemas["ReceivableRow"][] = live(db)
        .filter(isExported)
        .filter(
          (p) =>
            !q.get("customer_id") || customerRef(db, p.customer_id).id === q.get("customer_id"),
        )
        .filter((p) => !q.get("currency") || p.currency === q.get("currency"))
        .filter(
          (p) =>
            (!from && !to) || ((!from || FIXED_DUE_DATE >= from) && (!to || FIXED_DUE_DATE <= to)),
        )
        .map((p) => {
          const money = { amount: formatTwoDecimals(p.invoice.total), currency: p.currency };
          return {
            id: pkgRef(db, p.id).id,
            package: pkgRef(db, p.id),
            customer: customerRef(db, p.customer_id),
            amount: { ...money },
            balance: { ...money },
            paid_state: "UNPAID" as const,
            due_date: FIXED_DUE_DATE,
            aging_bucket: "CURRENT" as const,
          };
        });
      const byCurrency = new Map<string, { count: number; cents: number }>();
      for (const r of rows) {
        const t = byCurrency.get(r.amount.currency) ?? { count: 0, cents: 0 };
        byCurrency.set(r.amount.currency, {
          count: t.count + 1,
          cents: t.cents + Math.round(Number(r.amount.amount) * 100),
        });
      }
      const money = (currency: string, cents: number) => ({
        amount: (cents / 100).toFixed(2),
        currency: currency as "AZN",
      });
      const totals = [...byCurrency].map(([currency, t]) => ({
        currency: currency as "AZN",
        count: t.count,
        amount: money(currency, t.cents),
        balance: money(currency, t.cents),
        overdue_balance: money(currency, 0),
      }));
      if (q.get("format") === "csv") {
        const lines = rows.map(
          (r) =>
            `"${r.package.invoice_number}","${r.customer.name}","${r.amount.currency}","${r.amount.amount}","${r.balance.amount}","${r.paid_state}","${r.due_date}","","${r.aging_bucket}"`,
        );
        const head =
          "invoice_number,customer,currency,amount,balance,paid_state,due_date,overdue_days,aging_bucket";
        return new HttpResponse(`\ufeff${[head, ...lines].join("\r\n")}\r\n`, {
          headers: { "content-type": "text/csv; charset=utf-8" },
        });
      }
      const { items, next_cursor } = page(rows, url);
      return json({
        items,
        totals,
        total_count: rows.length,
        excluded_unknown_due: 0,
        ...(next_cursor && { next_cursor }),
      });
    }),
  ),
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
  http.get(
    "*/v1/packages/:package_id/receivable/reminder-preview",
    route(ctx, ({ request, params }, db) => {
      requirePermission(currentUser(db, request), "MANAGE_RECEIVABLES");
      const pkg = packageOf(db, params.package_id);
      if (!isExported(pkg)) throw notFound();
      // the demo has no ledger: the whole invoice is unpaid and its fixed due date has passed
      const amount = `${formatTwoDecimals(pkg.invoice.total)} ${pkg.currency}`;
      return json({
        status: "DRAFT",
        subject: `Gecikmiş ödəniş xatırlatması: ${amount}`,
        body: `Hörmətli ${customerRef(db, pkg.customer_id).name},\n\nSon ödəniş tarixi ${FIXED_DUE_DATE} olan ${amount} məbləğində ödənişinizin vaxtı keçib. Zəhmət olmasa gecikmiş ödənişi ən qısa zamanda həyata keçirin.`,
        send_enabled: false,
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
