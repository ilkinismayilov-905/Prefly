"use client";

import type { Schemas } from "@payproof/api-client";
import { commentsText as t } from "@payproof/api-client/i18n";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/form-field";
import { commentError, useCreateComment } from "../queries";
import { MentionInput, mentionIds } from "./mention-input";

type Comment = Schemas["Comment"];

/** A reply keeps its parent's target (the server enforces it; this only has to be valid). */
const targetOf = ({ target, package_version }: Comment): Schemas["CommentTarget"] => ({
  type: target.type,
  ...(target.type === "VERSION" && { package_version }),
  ...(target.rule_id && { rule_id: target.rule_id }),
  ...(target.field_path && { field_path: target.field_path }),
  ...(target.task_id && { task_id: target.task_id }),
});

/** New comment on the package, or a reply (`reply` set). Needs COMMENT; the panel hides it otherwise. */
export function Composer({
  packageId,
  reply,
  onClear,
}: {
  packageId: string;
  reply: Comment | null;
  onClear: () => void;
}) {
  const [text, setText] = useState("");
  const [mentions, setMentions] = useState<Schemas["UserRef"][]>([]);
  const create = useCreateComment(packageId);
  const done = () => (setText(""), setMentions([]), onClear());
  return (
    <form
      className="flex flex-col gap-2"
      onSubmit={(e) => {
        e.preventDefault();
        create.mutate(
          {
            body: text.trim(),
            target: reply ? targetOf(reply) : { type: "PACKAGE" },
            ...(reply && { parent_id: reply.id }),
            mention_user_ids: mentionIds(text, mentions),
          },
          { onSuccess: done },
        );
      }}
    >
      <Field
        label={reply ? t.replyLabel(reply.author.full_name) : t.composerLabel}
        error={create.error && commentError(create.error)}
      >
        {(id, describedBy) => (
          <MentionInput
            id={id}
            packageId={packageId}
            value={text}
            mentions={mentions}
            describedBy={describedBy}
            onChange={(v, m) => (setText(v), setMentions(m))}
          />
        )}
      </Field>
      <div className="flex gap-1.5">
        <Button type="submit" size="sm" disabled={!text.trim() || create.isPending}>
          {t.send}
        </Button>
        {reply && (
          <Button type="button" size="sm" variant="ghost" onClick={onClear}>
            {t.cancel}
          </Button>
        )}
      </div>
    </form>
  );
}
