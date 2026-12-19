"use client";

import { Upload } from "lucide-react";
import { useState } from "react";
import { cn } from "@/lib/utils";
import { selectText as t } from "../texts-select";

/**
 * A label around a real file input: Tab focuses it (ring on the whole zone), Enter/Space opens the
 * picker, and dropping files works with the mouse. The input is visually hidden, not removed.
 */
export function FileDropzone({
  onFiles,
  busy = false,
}: {
  onFiles: (files: File[]) => void;
  busy?: boolean;
}) {
  const [over, setOver] = useState(false);
  const take = (list: FileList | null) => list?.length && onFiles([...list]);
  return (
    <label
      onDragOver={(e) => {
        e.preventDefault();
        setOver(true);
      }}
      onDragLeave={() => setOver(false)}
      onDrop={(e) => {
        e.preventDefault();
        setOver(false);
        if (!busy) take(e.dataTransfer.files);
      }}
      aria-busy={busy || undefined}
      className={cn(
        "border-border-strong bg-surface text-text-2 has-focus-visible:ring-ring flex cursor-pointer flex-col items-center gap-1 rounded-md border-2 border-dashed px-4 py-8 text-center has-focus-visible:ring-2",
        over && "border-brand bg-brand-50",
        busy && "cursor-progress opacity-70",
      )}
    >
      <Upload aria-hidden className="text-text-3 size-6" strokeWidth={1.6} />
      <span className="text-text text-sm font-semibold">{t.dropTitle}</span>
      <span className="text-xs">{t.dropHint}</span>
      <span className="bg-primary text-primary-foreground mt-1 rounded-lg px-3 py-1.5 text-sm font-medium">
        {t.choose}
      </span>
      <input
        type="file"
        multiple
        disabled={busy}
        accept="application/pdf,image/*,.xlsx,.csv"
        className="sr-only"
        onChange={(e) => {
          take(e.target.files);
          e.target.value = ""; // choosing the same file again must fire change
        }}
      />
    </label>
  );
}
