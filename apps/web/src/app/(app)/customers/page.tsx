import { Suspense } from "react";
import { SkeletonTable } from "@/components/ui/skeleton";
import { CustomerRegistry } from "@/features/customers";

export default function CustomersPage() {
  // search and the archived toggle live in the URL (useSearchParams)
  return (
    <Suspense fallback={<SkeletonTable rows={6} columns={5} />}>
      <CustomerRegistry />
    </Suspense>
  );
}
