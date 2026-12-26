import { ApiError } from "@payproof/api-client";
import { BalancePanel } from "./balance-panel";
import { Ledger } from "./ledger";
import { useReceivable } from "./queries";
import { RecordPaymentForm } from "./record-payment-form";
import { ReminderPreview } from "./reminder-preview";

export interface ReceivableSectionProps {
  packageId: string;
  packageStatus: string;
}

export function ReceivableSection({ packageId, packageStatus }: ReceivableSectionProps) {
  const isExported = packageStatus === "EXPORTED";
  const { data, error, isError, isLoading } = useReceivable(packageId, isExported);

  if (packageId === "" || !isExported) {
    return null;
  }

  if (isLoading) {
    return (
      <section
        aria-busy="true"
        aria-label="Balans məlumatları yüklənir"
        className="border-border animate-pulse rounded-md border p-4"
      >
        <div className="bg-border mb-3 h-4 w-36 rounded" />
        <div className="space-y-2">
          <div className="bg-border h-3 w-full rounded" />
          <div className="bg-border h-3 w-3/4 rounded" />
        </div>
      </section>
    );
  }

  if (isError || error) {
    if (error instanceof ApiError && error.status === 404) {
      return null;
    }

    return (
      <section
        role="alert"
        className="border-border rounded-md border px-4 py-3 text-sm text-danger"
      >
        Balans məlumatlarını yükləmək mümkün olmadı.
      </section>
    );
  }

  if (!data) {
    return null;
  }

  return (
    <>
      <BalancePanel receivable={data} />
      <Ledger packageId={packageId} entries={data.entries ?? []} />
      <ReminderPreview packageId={packageId} overdueDays={data.overdue_days} />
      <RecordPaymentForm packageId={packageId} currency={data.balance.currency} />
    </>
  );
}
