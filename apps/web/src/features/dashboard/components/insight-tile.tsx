import Link from "next/link";
import type { ReactNode } from "react";
import { insightText as t } from "@payproof/api-client/i18n";

/** One figure that opens the registry (or another screen) filtered the way the figure is counted. */
export function Tile({
  label,
  href,
  children,
  note,
}: {
  label: string;
  href: string;
  children: ReactNode;
  note?: ReactNode;
}) {
  return (
    <Link
      href={href}
      aria-label={`${label}: ${t.open}`}
      className="border-border bg-surface hover:bg-hover focus-visible:ring-ring flex min-w-0 flex-col gap-1 rounded-md border p-3 outline-none focus-visible:ring-2"
    >
      <span className="text-text-2 text-xs">{label}</span>
      <span className="text-base font-semibold tabular-nums">{children}</span>
      {note && <span className="text-text-3 text-xs">{note}</span>}
    </Link>
  );
}

export const Grid = ({ children }: { children: ReactNode }) => (
  <div className="grid grid-cols-[repeat(auto-fit,minmax(14rem,1fr))] gap-2">{children}</div>
);
