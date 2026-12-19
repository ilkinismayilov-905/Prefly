import type { Schemas } from "@payproof/api-client";
import { commentsText as t } from "@payproof/api-client/i18n";

/** Cuts `text` around the `@Name` tokens of the mentioned people; every piece stays a string. */
export function splitMentions(text: string, names: string[]) {
  const tokens = names.map((n) => `@${n}`);
  const parts: { text: string; mention: boolean }[] = [];
  let rest = text;
  while (rest) {
    const hits = tokens.map((k) => ({ k, at: rest.indexOf(k) })).filter((h) => h.at >= 0);
    const first = hits.sort((a, b) => a.at - b.at || b.k.length - a.k.length)[0];
    if (!first) break;
    if (first.at) parts.push({ text: rest.slice(0, first.at), mention: false });
    parts.push({ text: first.k, mention: true });
    rest = rest.slice(first.at + first.k.length);
  }
  if (rest) parts.push({ text: rest, mention: false });
  return parts;
}

/**
 * The comment text as plain text only: React text nodes, no HTML, no markdown, no links (a URL
 * stays a string nobody can click by accident). Hidden comments show a placeholder; only
 * MODERATE_COMMENTS readers get the reason (the server also withholds it from everyone else).
 */
export function CommentBody({ comment }: { comment: Schemas["Comment"] }) {
  if (comment.hidden_at)
    return (
      <p className="text-text-3 text-sm italic">
        {t.hidden}
        {comment.hidden_reason && ` ${t.hiddenReason(comment.hidden_reason)}`}
      </p>
    );
  return (
    <p className="text-sm break-words whitespace-pre-wrap">
      {splitMentions(
        comment.body ?? "",
        comment.mentions.map((m) => m.full_name),
      ).map((part, i) =>
        part.mention ? (
          <b key={i} className="text-brand font-semibold">
            {part.text}
          </b>
        ) : (
          part.text
        ),
      )}
    </p>
  );
}
