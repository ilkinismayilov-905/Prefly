import Link from "next/link";
import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

/** Phone form of a table: one block per row, the whole block opens it (stretched link). */
export function CompactList({
  label,
  className,
  children,
}: {
  label: string;
  className?: string;
  children: ReactNode;
}) {
  return (
    <ul aria-label={label} className={className}>
      {children}
    </ul>
  );
}

export function CompactItem({
  href,
  title,
  aside,
  meta,
  className,
}: {
  href: string;
  title: ReactNode;
  aside?: ReactNode;
  meta?: ReactNode;
  className?: string;
}) {
  return (
    <li
      className={cn(
        "border-border hover:bg-surface-2 relative border-b px-3 py-2.5 text-sm last:border-b-0",
        className,
      )}
    >
      <div className="flex items-baseline justify-between gap-3">
        <Link
          href={href}
          className="focus-visible:ring-ring rounded-sm font-medium tabular-nums outline-none after:absolute after:inset-0 focus-visible:ring-2"
        >
          {title}
        </Link>
        {aside && <span className="text-text-2 text-xs tabular-nums">{aside}</span>}
      </div>
      {meta && <div className="text-text-3 flex flex-wrap gap-x-1 text-xs">{meta}</div>}
    </li>
  );
}
