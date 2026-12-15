import { Suspense } from "react";
import { SkeletonTable } from "@/components/ui/skeleton";
import { RulesScreen } from "@/features/customers";

export default function RulesPage() {
  // the selected customer lives in the URL (useSearchParams)
  return (
    <Suspense fallback={<SkeletonTable rows={6} columns={2} />}>
      <RulesScreen />
    </Suspense>
  );
}
