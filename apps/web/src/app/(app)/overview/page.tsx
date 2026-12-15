import { Suspense } from "react";
import { SkeletonTable } from "@/components/ui/skeleton";
import { OverviewScreen } from "@/features/dashboard";

export default function OverviewPage() {
  // useSearchParams (the queue view lives in the URL) needs a Suspense boundary when prerendered
  return (
    <Suspense fallback={<SkeletonTable rows={8} columns={5} />}>
      <OverviewScreen />
    </Suspense>
  );
}
