"use client";

import type { Schemas } from "@payproof/api-client";
import { commentsText as t } from "@payproof/api-client/i18n";
import { useId, useState } from "react";
import { Button } from "@/components/ui/button";
import { fieldInput } from "@/components/ui/form-field";
import { commentError, useEditComment, useHideComment } from "../queries";
import { MentionInput, mentionIds } from "./mention-input";

/** Edit one's own comment: the mention ids follow the names still in the text. */
export function Editor({
  comment,
  packageId,
  onDone,
}: {
  comment: Schemas["Comment"];
  packageId: string;
  onDone: () => void;
}) {
  const [text, setText] = useState(comment.body ?? "");
  const [mentions, setMentions] = useState(comment.mentions);
  const edit = useEditComment(packageId);
  const id = useId();
  return (
    <form
      className="flex flex-col gap-2"
      onSubmit={(e) => {
        e.preventDefault();
        edit.mutate(
          { id: comment.id, body: text.trim(), mention_user_ids: mentionIds(text, mentions) },
          { onSuccess: onDone },
        );
      }}
    >
      <label htmlFor={id} className="sr-only">
        {t.edit}
      </label>
      <MentionInput
        id={id}
        packageId={packageId}
        value={text}
        mentions={mentions}
        onChange={(v, m) => (setText(v), setMentions(m))}
      />
      {edit.error && (
        <p role="alert" className="text-danger text-sm">
          {commentError(edit.error)}
        </p>
      )}
      <div className="flex gap-1.5">
        <Button type="submit" size="sm" disabled={!text.trim() || edit.isPending}>
          {t.save}
        </Button>
        <Button type="button" size="sm" variant="ghost" onClick={onDone}>
          {t.cancel}
        </Button>
      </div>
    </form>
  );
}

/** Hide instead of delete: a reason of 5+ characters (kept for moderators). */
export function HideForm({
  id,
  packageId,
  onDone,
}: {
  id: string;
  packageId: string;
  onDone: () => void;
}) {
  const [reason, setReason] = useState("");
  const hide = useHideComment(packageId);
  return (
    <form
      className="flex flex-wrap items-center gap-1.5"
      onSubmit={(e) => {
        e.preventDefault();
        hide.mutate({ id, reason: reason.trim() }, { onSuccess: onDone });
      }}
    >
      <input
        aria-label={t.hideReason}
        placeholder={t.hideReason}
        value={reason}
        onChange={(e) => setReason(e.target.value)}
        className={`${fieldInput} max-w-xs flex-1 text-sm`}
      />
      <Button
        type="submit"
        size="sm"
        variant="destructive"
        disabled={reason.trim().length < 5 || hide.isPending}
      >
        {t.hideConfirm}
      </Button>
      <Button type="button" size="sm" variant="ghost" onClick={onDone}>
        {t.cancel}
      </Button>
      {hide.error && (
        <p role="alert" className="text-danger w-full text-sm">
          {commentError(hide.error)}
        </p>
      )}
    </form>
  );
}
