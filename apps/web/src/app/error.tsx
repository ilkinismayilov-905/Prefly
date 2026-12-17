"use client";

import { StatePage } from "@/components/ui/states";

/** Last-resort boundary for an unexpected render error; the digest lets support find the log line. */
export default function RouteError({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  return (
    <main className="flex min-h-dvh items-center justify-center">
      <StatePage kind="error" onRetry={reset} code={error.digest} />
    </main>
  );
}
