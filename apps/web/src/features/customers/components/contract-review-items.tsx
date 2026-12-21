"use client";

import { profileText as t } from "@payproof/api-client/i18n";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { QueryError } from "@/components/ui/query-error";
import { SkeletonText } from "@/components/ui/skeleton";
import { useCan } from "@/features/auth";
import { useContractReviews, useDecideContractReview, useRequirementHistory } from "../queries";

export function ContractReviewItems({ customerId }: { customerId: string }) {
  const canManage = useCan("MANAGE_REQUIREMENTS");
  const reviews = useContractReviews(customerId);
  const expectedVersion = useRequirementHistory(customerId, canManage).data?.[0]?.version ?? 0;
  const decide = useDecideContractReview();
  const [dismissId, setDismissId] = useState<string | null>(null);
  const [note, setNote] = useState("");
  const [noteError, setNoteError] = useState<string | null>(null);

  if (reviews.isPending) return <SkeletonText lines={2} />;
  if (reviews.isError)
    return <QueryError error={reviews.error} onRetry={() => void reviews.refetch()} />;

  const openItems = (reviews.data ?? []).filter((item) => item.status === "OPEN");
  if (openItems.length === 0) return <p className="text-text-2 text-sm">{t.reviews.empty}</p>;

  const submitDismiss = (id: string) => {
    const trimmed = note.trim();
    if (trimmed.length < 10 || trimmed.length > 500) {
      setNoteError(t.reviews.noteError);
      return;
    }
    decide.mutate(
      { review_id: id, action: "dismiss", note: trimmed },
      {
        onSuccess: () => {
          setDismissId(null);
          setNote("");
          setNoteError(null);
        },
      },
    );
  };

  return (
    <div className="flex flex-col gap-2">
      <h3 className="text-text text-sm font-medium">{t.reviews.title}</h3>
      {decide.isError && (
        <p role="alert" className="text-sm text-red-600">
          {t.reviews.error}
        </p>
      )}
      <ol className="flex flex-col gap-2">
        {openItems.map((item) => (
          <li
            key={item.id}
            className="border-border flex flex-col gap-1.5 rounded-md border p-3 text-sm"
          >
            <div className="flex items-center justify-between gap-2">
              <span className="font-medium">{item.reason}</span>
              <span className="text-text-2 text-xs">{item.kind}</span>
            </div>
            {item.quote && (
              <p className="text-text-2 text-xs">
                {item.page != null && `${t.reviews.sourcePage(item.page)}: `}
                {item.quote}
              </p>
            )}
            <p className="text-text-2 text-xs">
              {t.reviews.current}: {item.value}
              {item.proposed_value != null && ` · ${t.reviews.proposed}: ${item.proposed_value}`}
              {` · ${t.reviews.impact(item.impact_packages ?? 0)}`}
            </p>
            {canManage && (
              <div className="flex flex-col gap-2 pt-1">
                <div className="flex gap-2">
                  <Button
                    size="sm"
                    disabled={decide.isPending}
                    onClick={() =>
                      decide.mutate({
                        review_id: item.id,
                        action: "accept",
                        expected_version: expectedVersion,
                      })
                    }
                  >
                    {t.reviews.accept}
                  </Button>
                  <Button
                    size="sm"
                    variant="outline"
                    disabled={decide.isPending}
                    onClick={() => {
                      setDismissId(item.id);
                      setNote("");
                      setNoteError(null);
                    }}
                  >
                    {t.reviews.dismiss}
                  </Button>
                </div>
                {dismissId === item.id && (
                  <div className="flex flex-col gap-1.5">
                    <textarea
                      aria-label={t.reviews.noteLabel}
                      placeholder={t.reviews.notePlaceholder}
                      value={note}
                      onChange={(e) => {
                        setNote(e.target.value);
                        setNoteError(null);
                      }}
                      className="border-border bg-surface rounded border p-2 text-sm"
                    />
                    {noteError && (
                      <p role="alert" className="text-xs text-red-600">
                        {noteError}
                      </p>
                    )}
                    <div className="flex gap-2">
                      <Button
                        size="sm"
                        disabled={decide.isPending}
                        onClick={() => submitDismiss(item.id)}
                      >
                        {t.reviews.confirmDismiss}
                      </Button>
                      <Button size="sm" variant="outline" onClick={() => setDismissId(null)}>
                        {t.reviews.cancel}
                      </Button>
                    </div>
                  </div>
                )}
              </div>
            )}
          </li>
        ))}
      </ol>
    </div>
  );
}
