"use client";

import type { Schemas } from "@payproof/api-client";
import { commentsText as t, ruleLabel } from "@payproof/api-client/i18n";
import { useState, type ReactNode } from "react";
import { DateTime } from "@/components/format";
import { Button } from "@/components/ui/button";
import { CommentBody } from "./comment-body";
import { Editor, HideForm } from "./comment-forms";

type Comment = Schemas["Comment"];

/** What the comment is bound to: the whole package, one version, a rule/field, or a task. */
export function targetLabel({ target, package_version }: Comment) {
  if (target.type === "VERSION") return t.target.VERSION(package_version);
  if (target.type === "ISSUE")
    return t.target.ISSUE(target.rule_id ? ruleLabel(target.rule_id) : (target.field_path ?? ""));
  return t.target[target.type];
}

const badge =
  "bg-surface-2 text-text-2 border-border rounded-sm border px-1.5 py-px text-[11px] font-bold";

/**
 * One comment (`<li id="comment-<id>">`, the deep-link anchor). Edit: the author with COMMENT;
 * hide: the author with COMMENT or anyone with MODERATE_COMMENTS. No COMMENT (auditor) → read only.
 */
export function CommentItem({
  comment,
  packageId,
  meId,
  canComment,
  canModerate,
  onReply,
  children,
}: {
  comment: Comment;
  packageId: string;
  meId?: string;
  canComment: boolean;
  canModerate: boolean;
  onReply?: () => void;
  children?: ReactNode;
}) {
  const [mode, setMode] = useState<"edit" | "hide" | null>(null);
  const live = !comment.hidden_at;
  const mine = canComment && comment.author.id === meId;
  const done = () => setMode(null);
  return (
    <li
      id={`comment-${comment.id}`}
      tabIndex={-1}
      className="border-border flex scroll-mt-20 flex-col gap-1.5 border-b py-2.5 outline-none last:border-b-0 focus:bg-brand-50"
    >
      <div className="flex flex-wrap items-center gap-x-2 gap-y-1 text-xs">
        <b className="text-sm">{comment.author.full_name}</b>
        <span className="text-text-3">{comment.author.title}</span>
        <DateTime value={comment.created_at} className="text-text-3" />
        {comment.edited_at && <span className="text-text-3">({t.edited})</span>}
        <span className={badge}>{t.version(comment.package_version)}</span>
        <span className={badge}>{targetLabel(comment)}</span>
      </div>
      {mode === "edit" ? (
        <Editor comment={comment} packageId={packageId} onDone={done} />
      ) : (
        <CommentBody comment={comment} />
      )}
      {live && mode === null && (
        <div className="flex gap-1">
          {canComment && onReply && (
            <Button size="sm" variant="ghost" onClick={onReply}>
              {t.reply}
            </Button>
          )}
          {mine && (
            <Button size="sm" variant="ghost" onClick={() => setMode("edit")}>
              {t.edit}
            </Button>
          )}
          {(mine || canModerate) && (
            <Button size="sm" variant="ghost" onClick={() => setMode("hide")}>
              {t.hide}
            </Button>
          )}
        </div>
      )}
      {mode === "hide" && <HideForm id={comment.id} packageId={packageId} onDone={done} />}
      {children}
    </li>
  );
}
