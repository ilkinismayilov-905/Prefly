import type { Schemas } from "@payproof/api-client";

const PAID_STATE_LABELS: Record<Schemas["Receivable"]["paid_state"], string> = {
  PARTIAL: "Qismən ödənilib",
  PAID: "Ödənilib",
  UNPAID: "Ödənilməyib",
};

export interface BalancePanelProps {
  receivable: Schemas["Receivable"];
}

export function BalancePanel({ receivable }: BalancePanelProps) {
  const paidStateLabel = PAID_STATE_LABELS[receivable.paid_state] ?? receivable.paid_state;
  const overdueLabel =
    receivable.overdue_days == null || receivable.overdue_days <= 0
      ? "Gecikmə yoxdur (Cari)"
      : `${receivable.overdue_days} gün`;

  const rows = [
    { label: "Ödəniş vəziyyəti", value: paidStateLabel, mono: false },
    { label: "Son ödəmə tarixi", value: receivable.due_date, mono: true },
    {
      label: "Ümumi məbləğ",
      value: `${receivable.amount.amount} ${receivable.amount.currency}`,
      mono: true,
    },
    {
      label: "Qalıq borc",
      value: `${receivable.balance.amount} ${receivable.balance.currency}`,
      mono: true,
    },
    { label: "Gecikmə müddəti", value: overdueLabel, mono: false },
  ];

  return (
    <section
      aria-label="Balans məlumatları"
      className="border-border overflow-hidden rounded-md border text-sm"
    >
      <div className="border-border text-text border-b px-4 py-3 font-medium">
        Balans məlumatları
      </div>
      <dl className="divide-border divide-y">
        {rows.map((row) => (
          <div key={row.label} className="flex items-center justify-between gap-4 px-4 py-3">
            <dt className="text-text-2">{row.label}</dt>
            <dd className={row.mono ? "text-text font-mono text-xs" : "text-text font-medium"}>
              {row.value}
            </dd>
          </div>
        ))}
      </dl>
    </section>
  );
}
