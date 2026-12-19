"use client";

import type { Schemas } from "@payproof/api-client";
import { commentsText as t, ui } from "@payproof/api-client/i18n";
import { useState, type ReactNode } from "react";
import { Button } from "@/components/ui/button";
import { Banner, Panel } from "@/components/ui/layout";
import { Loading, SkeletonText } from "@/components/ui/skeleton";
import { useCan, useMe } from "@/features/auth";
import { useCommentAnchor } from "../anchor";
import { useComments } from "../queries";
import { CommentItem } from "./comment-item";
import { Composer } from "./comment-composer";

type Comment = Schemas["Comment"];

/**
 * Package comments, oldest first, replies under their thread. Writing needs COMMENT, hiding
 * someone else's comment MODERATE_COMMENTS; the auditor (VIEW only) gets no composer and no controls.
 */
export function CommentPanel({ packageId }: { packageId: string }) {
  const list = useComments(packageId);
  const me = useMe().data?.id;
  const canComment = useCan("COMMENT");
  const canModerate = useCan("MODERATE_COMMENTS");
  const [reply, setReply] = useState<Comment | null>(null);
  useCommentAnchor(list.isSuccess);

  const byId = new Map((list.data ?? []).map((c) => [c.id, c]));
  const rootOf = (c: Comment): string =>
    c.parent_id && byId.get(c.parent_id) ? rootOf(byId.get(c.parent_id)!) : c.id;
  const roots = (list.data ?? []).filter((c) => rootOf(c) === c.id);
  const item = (c: Comment, children?: ReactNode) => (
    <CommentItem
      key={c.id}
      comment={c}
      packageId={packageId}
      meId={me}
      canComment={canComment}
      canModerate={canModerate}
      onReply={() => setReply(c)}
    >
      {children}
    </CommentItem>
  );

  return (
    <Panel title={t.title}>
      <p className="text-text-3 mb-2 text-xs">{t.internalOnly}</p>
      {list.isPending && (
        <Loading>
          <SkeletonText lines={3} />
        </Loading>
      )}
      {list.isError && (
        <Banner
          tone="danger"
          role="alert"
          title={t.loadFailed}
          actions={
            <Button variant="outline" size="sm" onClick={() => list.refetch()}>
              {ui.retry}
            </Button>
          }
        >
          {list.error.message}
        </Banner>
      )}
      {list.isSuccess && !roots.length && <p className="text-text-2 text-sm">{t.empty}</p>}
      <ul className="mb-3">
        {roots.map((root) => {
          const replies = (list.data ?? []).filter((c) => c !== root && rootOf(c) === root.id);
          return item(
            root,
            replies.length > 0 && (
              <ul className="border-border ml-4 border-l pl-3">{replies.map((c) => item(c))}</ul>
            ),
          );
        })}
      </ul>
      {canComment ? (
        <Composer packageId={packageId} reply={reply} onClear={() => setReply(null)} />
      ) : (
        <p className="text-text-2 text-sm">{t.readOnly}</p>
      )}
    </Panel>
  );
}
