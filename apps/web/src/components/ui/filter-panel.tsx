import { ui } from "@payproof/api-client/i18n";
import type { ReactNode } from "react";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

/** Row of filter controls above a list. `onClear` adds the shared "clear filters" button. */
export function FilterPanel({
  label,
  onClear,
  className,
  children,
}: {
  label: string;
  onClear?: () => void;
  className?: string;
  children: ReactNode;
}) {
  return (
    <div
      role="group"
      aria-label={label}
      className={cn("border-border flex flex-wrap items-center gap-2 border-b p-4", className)}
    >
      {children}
      {onClear && (
        <Button variant="ghost" onClick={onClear}>
          {ui.clearFilters}
        </Button>
      )}
    </div>
  );
}
