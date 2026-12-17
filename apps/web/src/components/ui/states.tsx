import { stateText } from "@payproof/api-client/i18n";
import {
  Clock,
  RefreshCw,
  SearchX,
  ShieldAlert,
  TriangleAlert,
  WifiOff,
  type LucideIcon,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

export type StateKind = "forbidden" | "notFound" | "conflict" | "rateLimited" | "offline" | "error";

const icons: Record<StateKind, LucideIcon> = {
  forbidden: ShieldAlert,
  notFound: SearchX,
  conflict: RefreshCw,
  rateLimited: Clock,
  offline: WifiOff,
  error: TriangleAlert,
};

export function StatePage({
  kind,
  onRetry,
  code,
  className,
}: {
  kind: StateKind;
  onRetry?: () => void;
  code?: string;
  className?: string;
}) {
  const Icon = icons[kind];
  return (
    <div
      role={kind === "error" ? "alert" : "status"}
      className={cn(
        "text-text-2 mx-auto flex max-w-md flex-col items-center gap-2 px-6 py-16 text-center",
        className,
      )}
    >
      <Icon aria-hidden className="text-text-3 size-5" strokeWidth={1.6} />
      <h2 className="text-text text-base font-semibold">{stateText[kind].title}</h2>
      <p className="text-sm">{stateText[kind].body}</p>
      {code && <p className="text-text-3 font-mono text-xs">{code}</p>}
      {onRetry && (
        <Button variant="outline" onClick={onRetry} className="mt-2">
          {stateText.retry}
        </Button>
      )}
    </div>
  );
}
