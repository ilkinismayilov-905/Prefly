"use client";

import type { Schemas } from "@payproof/api-client";
import { commentsText as t } from "@payproof/api-client/i18n";
import { useId, useRef, useState, type ChangeEvent, type KeyboardEvent } from "react";
import { fieldInput } from "@/components/ui/form-field";
import { cn } from "@/lib/utils";
import { useMentionCandidates } from "../queries";

type UserRef = Schemas["UserRef"];

/** Ids of the people still named in the text: a mention deleted from the text is not sent. */
export const mentionIds = (text: string, mentions: UserRef[]) =>
  mentions.filter((m) => text.includes(`@${m.full_name}`)).map((m) => m.id);

/** `@` + letters right before the caret (start of text or after a space) opens the search. */
const OPEN = /(?:^|\s)@([^\s@]*)$/u;

/**
 * Textarea with a mention search (ARIA combobox): type `@`, ↑/↓ move, Enter picks, Esc closes.
 * The picked person is written as `@Name` and kept by id in `mentions`; only ids go to the API.
 */
export function MentionInput({
  packageId,
  id,
  value,
  mentions,
  onChange,
  describedBy,
}: {
  packageId: string;
  id?: string;
  value: string;
  mentions: UserRef[];
  onChange: (value: string, mentions: UserRef[]) => void;
  describedBy?: string;
}) {
  const list = useId();
  const field = useRef<HTMLTextAreaElement>(null);
  const [caret, setCaret] = useState(0);
  const [active, setActive] = useState(0);
  const [closed, setClosed] = useState(false);
  const before = value.slice(0, caret);
  const match = OPEN.exec(before);
  const found = useMentionCandidates(packageId, match?.[1] ?? "", !!match);
  const items = match && !closed ? (found.data ?? []) : [];
  const open = items.length > 0;
  const current = Math.min(active, items.length - 1);

  const pick = (user: UserRef) => {
    const at = before.lastIndexOf("@");
    const inserted = `${value.slice(0, at)}@${user.full_name} `;
    const next = mentions.some((m) => m.id === user.id) ? mentions : [...mentions, user];
    onChange(inserted + value.slice(caret), next);
    setCaret(inserted.length);
    requestAnimationFrame(() => field.current?.setSelectionRange(inserted.length, inserted.length));
  };

  const keys = (e: KeyboardEvent) => {
    if (!open) return;
    const move = { ArrowDown: 1, ArrowUp: items.length - 1 }[e.key];
    if (move !== undefined) setActive((current + move) % items.length);
    else if (e.key === "Enter") pick(items[current]!);
    else if (e.key === "Escape") setClosed(true);
    else return;
    e.preventDefault();
    if (e.key === "Escape") e.stopPropagation(); // not an enclosing dialog
  };

  const typed = (e: ChangeEvent<HTMLTextAreaElement>) => {
    setCaret(e.target.selectionStart);
    setActive(0);
    setClosed(false);
    onChange(e.target.value, mentions);
  };

  return (
    <div className="relative">
      <textarea
        ref={field}
        id={id}
        rows={3}
        value={value}
        placeholder={t.placeholder}
        role="combobox"
        aria-autocomplete="list"
        aria-expanded={open}
        aria-controls={list}
        aria-activedescendant={open ? `${list}-${current}` : undefined}
        aria-describedby={describedBy}
        onChange={typed}
        onSelect={(e) => setCaret(e.currentTarget.selectionStart)}
        onKeyDown={keys}
        className={cn(fieldInput, "min-h-20 resize-y text-sm")}
      />
      <ul
        id={list}
        role="listbox"
        aria-label={t.mentionList}
        hidden={!open}
        className="bg-surface border-border shadow-3 absolute top-full right-0 left-0 z-20 mt-1 max-h-48 overflow-auto rounded-md border py-1"
      >
        {items.map((u, i) => (
          <li
            key={u.id}
            id={`${list}-${i}`}
            role="option"
            aria-selected={i === current}
            // mouse down, not click: the textarea keeps focus and its caret
            onMouseDown={(e) => {
              e.preventDefault();
              pick(u);
            }}
            className={cn(
              "flex cursor-pointer flex-col px-3 py-1.5 text-sm pointer-coarse:min-h-11",
              i === current && "bg-brand-50",
            )}
          >
            <b>{u.full_name}</b>
            <span className="text-text-3 text-xs">{u.title}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}
