"use client";

import type { Schemas } from "@payproof/api-client";
import { formatMoney } from "@payproof/api-client/format";
import { type FormEvent, useState } from "react";
import { useReverseEntry } from "./queries";

type Entry = Schemas["ReceivableEntry"];

const messageOf = (error: unknown): string =>
  error instanceof Error && error.message ? error.message : "Geri qaytarma qeydə alınmadı";

export function ReverseForm({
  packageId,
  entry,
  onDone,
}: {
  packageId: string;
  entry: Entry;
  onDone: () => void;
}) {
  const mutation = useReverseEntry(packageId);
  const [reference, setReference] = useState("");
  const [note, setNote] = useState("");
  const [invalid, setInvalid] = useState(false);

  const submit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const ref = reference.trim();
    if (!ref) {
      setInvalid(true);
      return;
    }
    setInvalid(false);
    const text = note.trim();
    mutation.mutate(
      { entryId: entry.id, body: { reference: ref, ...(text ? { note: text } : {}) } },
      { onSuccess: onDone },
    );
  };
  const error = invalid
    ? "İstinad nömrəsi daxil edin"
    : mutation.isError
      ? messageOf(mutation.error)
      : null;

  return (
    <form
      aria-label="Ödənişi geri qaytar"
      onSubmit={submit}
      className="border-border bg-surface-2 space-y-2 rounded-md border p-3"
    >
      <p className="text-text-2">
        {formatMoney({ amount: entry.amount, currency: entry.currency })} · {entry.reference} — yeni
        qarşı qeyd yaradılır, köhnə qeyd dəyişmir.
      </p>
      {error && (
        <div role="alert" className="text-danger">
          {error}
        </div>
      )}
      <label className="block">
        <span className="text-text-2 block">İstinad nömrəsi</span>
        <input
          value={reference}
          maxLength={100}
          onChange={(e) => setReference(e.target.value)}
          className="border-border w-full rounded-md border px-3 py-2"
        />
      </label>
      <label className="block">
        <span className="text-text-2 block">Səbəb</span>
        <textarea
          value={note}
          maxLength={500}
          rows={2}
          onChange={(e) => setNote(e.target.value)}
          className="border-border w-full rounded-md border px-3 py-2"
        />
      </label>
      <div className="flex gap-2">
        <button
          type="submit"
          disabled={mutation.isPending}
          className="border-border rounded-md border px-3 py-2 font-medium disabled:opacity-50 pointer-coarse:min-h-11"
        >
          {mutation.isPending ? "Göndərilir..." : "Geri qaytarmanı təsdiqlə"}
        </button>
        <button
          type="button"
          onClick={onDone}
          className="rounded-md px-3 py-2 pointer-coarse:min-h-11"
        >
          Ləğv et
        </button>
      </div>
    </form>
  );
}
