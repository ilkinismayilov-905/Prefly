import { formatDateTime } from "@payproof/api-client/format";
import { Button } from "@/components/ui/button";
import { QueryError } from "@/components/ui/query-error";
import { SkeletonTable } from "@/components/ui/skeleton";
import { useInboxReview, useReprocessInbox } from "./queries";

const STATUS_LABELS: Record<string, string> = {
  NEEDS_REVIEW: "Operator yoxlayır",
  FAILED: "Xəta",
};

export function InboxListScreen() {
  const { data: items, isLoading, isError, error, refetch } = useInboxReview();
  const reprocess = useReprocessInbox();

  if (isLoading) {
    return <SkeletonTable rows={6} columns={4} />;
  }

  if (isError) {
    return <QueryError error={error} onRetry={() => refetch()} />;
  }

  if (!items || items.length === 0) {
    return (
      <div
        role="status"
        className="text-text-2 mx-auto max-w-md px-6 py-16 text-center text-sm"
      >
        Baxılmalı mesaj yoxdur
      </div>
    );
  }

  return (
    <div className="border-border overflow-x-auto rounded-md border">
      <table className="w-full border-collapse text-left text-sm">
        <thead className="border-border text-text-2 border-b text-xs font-medium">
          <tr>
            <th className="px-4 py-3">Qəbul vaxtı</th>
            <th className="px-4 py-3">Provayder</th>
            <th className="px-4 py-3">Status</th>
            <th className="px-4 py-3 text-right">Əməliyyat</th>
          </tr>
        </thead>
        <tbody className="divide-border divide-y">
          {items.map((item) => (
            <tr key={item.id}>
              <td className="text-text-2 px-4 py-3 font-mono text-xs">
                {formatDateTime(item.received_at)}
              </td>
              <td className="text-text px-4 py-3 font-medium">{item.provider}</td>
              <td className="text-text-2 px-4 py-3">
                {STATUS_LABELS[item.status] ?? item.status}
              </td>
              <td className="px-4 py-3 text-right">
                {item.status === "FAILED" && (
                  <Button
                    variant="outline"
                    disabled={reprocess.isPending && reprocess.variables === item.id}
                    onClick={() => reprocess.mutate(item.id)}
                  >
                    Yenidən emal et
                  </Button>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
