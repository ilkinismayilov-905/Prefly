import { Suspense } from "react";
import { SkeletonTable } from "@/components/ui/skeleton";
import { ReceivableReportScreen } from "@/features/receivables/report";

export default function ReceivablesPage() {
  // useSearchParams (filters live in the URL) needs a Suspense boundary when prerendered
  return (
    <Suspense fallback={<SkeletonTable rows={8} columns={6} />}>
      <ReceivableReportScreen />
    </Suspense>
  );
}
