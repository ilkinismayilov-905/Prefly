import { mockIds } from "@payproof/mocks";
import type { Schemas } from "@payproof/api-client";
import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { beforeEach, expect, test } from "vitest";
import { setToken } from "@/lib/auth";
import { renderWithQuery } from "@/test/render";
import { MentionInput, mentionIds } from "./mention-input";

beforeEach(() => setToken(`mock.${mockIds.user("u1")}`));

function Harness() {
  const [text, setText] = useState("");
  const [mentions, setMentions] = useState<Schemas["UserRef"][]>([]);
  return (
    <>
      <MentionInput
        packageId={mockIds.pkg("pkg_1042")}
        value={text}
        mentions={mentions}
        onChange={(v, m) => {
          setText(v);
          setMentions(m);
        }}
      />
      <output aria-label="ids">{mentionIds(text, mentions).join()}</output>
    </>
  );
}

test("@ opens the search; arrows move, Enter inserts the name and keeps the id", async () => {
  renderWithQuery(<Harness />);
  const box = screen.getByRole("combobox");
  await userEvent.type(box, "Salam @Rə");
  const option = await screen.findByRole("option", { name: /Rəşad Əliyev/ });
  expect(box).toHaveAttribute("aria-expanded", "true");
  expect(box).toHaveAttribute("aria-activedescendant", option.id);
  await userEvent.keyboard("{ArrowDown}{ArrowUp}{Enter}");
  expect(box).toHaveValue("Salam @Rəşad Əliyev ");
  expect(screen.getByLabelText("ids")).toHaveTextContent(mockIds.user("u2"));
  expect(box).toHaveAttribute("aria-expanded", "false");
});

test("Esc closes the list without changing the text", async () => {
  renderWithQuery(<Harness />);
  const box = screen.getByRole("combobox");
  await userEvent.type(box, "@");
  await screen.findAllByRole("option");
  await userEvent.keyboard("{Escape}");
  await waitFor(() => expect(box).toHaveAttribute("aria-expanded", "false"));
  expect(box).toHaveValue("@");
});

test("a mention removed from the text is not sent", () => {
  const rashad = { id: "u2", full_name: "Rəşad Əliyev", title: "", role: "approver" } as const;
  expect(mentionIds("@Rəşad Əliyev bax", [rashad])).toEqual(["u2"]);
  expect(mentionIds("bax", [rashad])).toEqual([]);
});
