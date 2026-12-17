"use client";

import { searchText } from "@payproof/api-client/i18n";
import { Building2, FileText, Search } from "lucide-react";
import { useRouter } from "next/navigation";
import { Dialog } from "radix-ui";
import { useEffect, useId, useState } from "react";
import { cn } from "@/lib/utils";
import { describePackage } from "../describe";
import { useSearch } from "../queries";

interface Row {
  key: string;
  href: string;
  title: string;
  detail: string;
  kind: "package" | "customer";
}

/** Ctrl/Cmd+K: invoices, POs and customers. Same invoice numbers differ by company, date, version, ID. */
export function CommandPalette({
  open,
  onOpenChange,
}: {
  open: boolean;
  onOpenChange: (v: boolean) => void;
}) {
  const router = useRouter();
  const listId = useId();
  const [q, setQ] = useState("");
  const [active, setActive] = useState(0);
  const { packages, customers, isPending } = useSearch(q);

  const rows: Row[] = [
    ...packages.map((p) => ({
      ...describePackage(p),
      href: `/packages/${p.id}`,
      kind: "package" as const,
    })),
    ...customers.map((c) => ({
      key: c.id,
      href: `/packages?customer_id=${c.id}`,
      title: c.name,
      detail: searchText.customerHint,
      kind: "customer" as const,
    })),
  ];
  const current = Math.min(active, Math.max(rows.length - 1, 0));
  const searching = q.trim().length >= 2;

  const go = (row: Row | undefined) => {
    if (!row) return;
    onOpenChange(false);
    router.push(row.href as never);
  };

  const onKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      const step = e.key === "ArrowDown" ? 1 : -1;
      setActive((current + step + rows.length) % Math.max(rows.length, 1));
    } else if (e.key === "Enter") {
      e.preventDefault();
      go(rows[current]);
    }
  };

  return (
    <Dialog.Root
      open={open}
      onOpenChange={(v) => {
        if (!v) setQ("");
        onOpenChange(v);
      }}
    >
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-50 bg-black/40" />
        <Dialog.Content
          aria-describedby={undefined}
          className="bg-surface border-border fixed top-[12vh] left-1/2 z-50 w-[min(560px,calc(100vw-24px))] -translate-x-1/2 rounded-lg border shadow-lg"
        >
          <Dialog.Title className="sr-only">{searchText.title}</Dialog.Title>
          <label className="border-border flex items-center gap-2 border-b px-3">
            <Search aria-hidden className="text-text-3 size-4 shrink-0" />
            <input
              role="combobox"
              aria-expanded={rows.length > 0}
              aria-controls={listId}
              aria-activedescendant={rows[current] ? `${listId}-${rows[current].key}` : undefined}
              aria-label={searchText.title}
              autoFocus
              maxLength={100}
              autoComplete="off"
              value={q}
              onChange={(e) => {
                setQ(e.target.value);
                setActive(0);
              }}
              onKeyDown={onKeyDown}
              placeholder={searchText.placeholder}
              className="placeholder:text-text-3 h-12 w-full min-w-0 bg-transparent text-md outline-none pointer-coarse:h-14"
            />
          </label>
          <div className="max-h-[50vh] overflow-y-auto p-1">
            <ul id={listId} role="listbox" aria-label={searchText.title}>
              {rows.map((row, i) => {
                const Icon = row.kind === "package" ? FileText : Building2;
                return (
                  <li
                    key={`${row.kind}-${row.key}`}
                    id={`${listId}-${row.key}`}
                    role="option"
                    aria-selected={i === current}
                    onMouseMove={() => setActive(i)}
                    onClick={() => go(row)}
                    className={cn(
                      "flex cursor-pointer items-start gap-2 rounded-md px-2.5 py-2 text-sm pointer-coarse:min-h-11",
                      i === current && "bg-brand-50",
                    )}
                  >
                    <Icon aria-hidden className="text-text-3 mt-0.5 size-4 shrink-0" />
                    <span className="min-w-0">
                      <b className="block truncate font-medium tabular-nums">{row.title}</b>
                      <span className="text-text-3 block truncate text-xs">{row.detail}</span>
                    </span>
                  </li>
                );
              })}
            </ul>
            <p role="status" className="text-text-3 px-2.5 py-2 text-xs">
              {!searching
                ? searchText.hint
                : isPending
                  ? searchText.loading
                  : rows.length === 0
                    ? searchText.none
                    : searchText.results(rows.length)}
            </p>
          </div>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}

/** Mounts the palette once and opens it on Ctrl/Cmd+K from anywhere in the app. */
export function useQuickSearchShortcut(toggle: () => void) {
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        toggle();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [toggle]);
}
