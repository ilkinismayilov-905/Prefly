"use client";

import { duplicateText as t } from "@payproof/api-client/i18n";
import { Banner } from "@/components/ui/layout";
import { useDismissDuplicates, useDuplicates } from "../duplicates";
import { DuplicateWarning } from "./duplicate-warning";

/** Possible duplicates of this package: hard matches are only shown, soft ones can be dismissed with a reason. */
export function PackageDuplicates({ id, canEdit }: { id: string; canEdit: boolean }) {
  const review = useDuplicates(id);
  const dismiss = useDismissDuplicates(id);
  if (review.isError)
    return (
      <Banner tone="warning" role="alert" title={t.loadFailed}>
        {null}
      </Banner>
    );
  if (!review.data) return null;
  return (
    <DuplicateWarning
      matches={review.data.matches}
      dismissal={review.data.dismissal}
      canDismiss={canEdit}
      onDismiss={(reason) => dismiss.mutate({ reason })}
      dismissing={dismiss.isPending}
      failed={dismiss.isError}
    />
  );
}
