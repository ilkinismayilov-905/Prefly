"use client";

import type { Schemas } from "@payproof/api-client";
import { formatDate, formatMoney } from "@payproof/api-client/format";
import { useState } from "react";
import { useMe } from "@/features/auth";
import { ReverseForm } from "./reverse-form";

type Entry = Schemas["ReceivableEntry"];

/** Append-only ledger: payments and their reversals; only a manager can reverse, once per payment. */
export function Ledger({ packageId, entries }: { packageId: string; entries: Entry[] }) {
  const canManage = useMe().data?.permissions?.includes("MANAGE_RECEIVABLES") ?? false;
  const [reversing, setReversing] = useState<string | null>(null);
  const reversed = new Set(
    entries.flatMap((e) => (e.reverses_entry_id ? [e.reverses_entry_id] : [])),
  );

  return (
    <section aria-label="Ödəniş tarixçəsi" className="border-border rounded-md border text-sm">
      <h3 className="border-border border-b px-4 py-3 font-medium">Ödəniş tarixçəsi</h3>
      {entries.length === 0 ? (
        <p className="text-text-3 px-4 py-3">Hələ ödəniş qeydə alınmayıb.</p>
      ) : (
        <ul className="divide-border divide-y">
          {entries.map((e) => (
            <li key={e.id} className="space-y-2 px-4 py-3">
              <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
                <span className="text-text-2">{formatDate(e.entry_date)}</span>
                <span className="font-mono tabular-nums">
                  {e.kind === "REVERSAL" ? "+" : "−"}
                  {formatMoney({ amount: e.amount, currency: e.currency })}
                </span>
                <span>{e.reference}</span>
                <span className="text-text-3">
                  {e.kind === "REVERSAL" ? "Qarşı qeyd" : "Ödəniş"}
                </span>
                {e.kind === "PAYMENT" && reversed.has(e.id) && (
                  <span className="text-text-3">Geri qaytarılıb</span>
                )}
                {e.kind === "PAYMENT" && !reversed.has(e.id) && canManage && (
                  <button
                    type="button"
                    onClick={() => setReversing(e.id)}
                    className="border-border ml-auto rounded-md border px-3 py-1 pointer-coarse:min-h-11"
                  >
                    Geri qaytar
                  </button>
                )}
              </div>
              {e.note && <p className="text-text-3">{e.note}</p>}
              {reversing === e.id && (
                <ReverseForm packageId={packageId} entry={e} onDone={() => setReversing(null)} />
              )}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
