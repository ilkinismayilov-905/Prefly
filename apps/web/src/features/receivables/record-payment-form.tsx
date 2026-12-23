import type { Schemas } from "@payproof/api-client";
import { type FormEvent, useState } from "react";
import { useMe } from "@/features/auth";
import { useRecordPayment } from "./queries";

const AMOUNT_PATTERN = /^\d+(\.\d{1,2})?$/;

const getTodayDate = () => new Date().toISOString().slice(0, 10);

const messageOf = (error: unknown): string =>
  error instanceof Error && error.message ? error.message : "Ödəniş qeydə alınmadı";

export interface RecordPaymentFormProps {
  packageId: string;
  currency: Schemas["RecordPayment"]["currency"];
}

export function RecordPaymentForm({ packageId, currency }: RecordPaymentFormProps) {
  const { data: me } = useMe();
  const mutation = useRecordPayment(packageId);

  const [amount, setAmount] = useState("");
  const [entryDate, setEntryDate] = useState(getTodayDate);
  const [reference, setReference] = useState("");
  const [note, setNote] = useState("");
  const [validationError, setValidationError] = useState<string | null>(null);

  if (!me?.permissions?.includes("MANAGE_RECEIVABLES")) {
    return null;
  }

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const trimmedAmount = amount.trim();
    const trimmedReference = reference.trim();
    if (!AMOUNT_PATTERN.test(trimmedAmount)) {
      setValidationError("Məbləğ düzgün formatda olmalıdır");
      return;
    }
    if (!trimmedReference) {
      setValidationError("İstinad nömrəsi daxil edin");
      return;
    }
    if (!entryDate) {
      return;
    }

    setValidationError(null);

    const trimmedNote = note.trim();
    mutation.mutate(
      {
        amount: trimmedAmount,
        currency,
        entry_date: entryDate,
        reference: trimmedReference,
        ...(trimmedNote ? { note: trimmedNote } : {}),
      },
      {
        onSuccess: () => {
          setAmount("");
          setEntryDate(getTodayDate());
          setReference("");
          setNote("");
        },
      },
    );
  };

  const errorMessage = validationError ?? (mutation.isError ? messageOf(mutation.error) : null);

  return (
    <form onSubmit={handleSubmit} className="border-border space-y-3 rounded-md border p-4 text-sm">
      <h3 className="text-text font-medium">Ödəniş qeydə al</h3>

      {errorMessage ? (
        <div role="alert" className="border-border text-danger rounded-md border px-3 py-2">
          {errorMessage}
        </div>
      ) : null}

      <div className="space-y-1">
        <label htmlFor="payment-amount" className="text-text-2 block">
          Məbləğ ({currency})
        </label>
        <input
          id="payment-amount"
          name="amount"
          type="text"
          inputMode="decimal"
          required
          pattern="^\d+(\.\d{1,2})?$"
          value={amount}
          onChange={(e) => setAmount(e.target.value)}
          className="border-border text-text w-full rounded-md border px-3 py-2 font-mono text-sm"
        />
      </div>

      <div className="space-y-1">
        <label htmlFor="payment-entry-date" className="text-text-2 block">
          Ödəniş tarixi
        </label>
        <input
          id="payment-entry-date"
          name="entry_date"
          type="date"
          required
          value={entryDate}
          onChange={(e) => setEntryDate(e.target.value)}
          className="border-border text-text w-full rounded-md border px-3 py-2 text-sm"
        />
      </div>

      <div className="space-y-1">
        <label htmlFor="payment-reference" className="text-text-2 block">
          İstinad nömrəsi
        </label>
        <input
          id="payment-reference"
          name="reference"
          type="text"
          required
          maxLength={100}
          value={reference}
          onChange={(e) => setReference(e.target.value)}
          className="border-border text-text w-full rounded-md border px-3 py-2 text-sm"
        />
      </div>

      <div className="space-y-1">
        <label htmlFor="payment-note" className="text-text-2 block">
          Qeyd
        </label>
        <textarea
          id="payment-note"
          name="note"
          maxLength={500}
          rows={2}
          value={note}
          onChange={(e) => setNote(e.target.value)}
          className="border-border text-text w-full rounded-md border px-3 py-2 text-sm"
        />
      </div>

      <button
        type="submit"
        disabled={mutation.isPending}
        className="border-border text-text rounded-md border px-4 py-2 font-medium disabled:opacity-50"
      >
        {mutation.isPending ? "Göndərilir..." : "Ödənişi qeydə al"}
      </button>
    </form>
  );
}
