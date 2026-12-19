import { mockIds } from "@payproof/mocks";
import { server } from "@payproof/mocks/node";
import { http, HttpResponse } from "msw";
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, test, vi } from "vitest";
import { setToken } from "@/lib/auth";
import { renderWithQuery } from "@/test/render";
import { NotificationBell } from "./notification-bell";

const nav = vi.hoisted(() => ({ push: vi.fn() }));
vi.mock("next/navigation", () => ({ useRouter: () => nav }));
beforeEach(() => {
  setToken(`mock.${mockIds.user("u1")}`);
  nav.push.mockReset();
});

const bell = () => screen.findByRole("button", { name: /^Bildirişlər, [1-9]\d* oxunmamış$/ });

test("opening lists notifications newest first; unread ones are marked for screen readers", async () => {
  renderWithQuery(<NotificationBell className="" />);
  await userEvent.click(await bell());
  const pop = await screen.findByRole("dialog", { name: "Bildirişlər" });
  expect(within(pop).getAllByRole("listitem").length).toBeGreaterThan(0);
  expect(within(pop).getAllByText("Oxunmamış:").length).toBeGreaterThan(0);
});

test("a click marks the notification read, closes the popover and opens its package", async () => {
  renderWithQuery(<NotificationBell className="" />);
  const before = Number((await bell()).getAttribute("aria-label")!.match(/\d+/)![0]);
  await userEvent.click(await bell());
  const pop = await screen.findByRole("dialog", { name: "Bildirişlər" });
  const first = within(pop)
    .getAllByRole("button")
    .find((b) => b.textContent?.startsWith("Oxunmamış:"))!;
  await userEvent.click(first);
  expect(nav.push).toHaveBeenCalledWith(expect.stringMatching(/^\/packages\/[0-9a-f-]{36}$/));
  expect(screen.queryByRole("dialog", { name: "Bildirişlər" })).toBeNull();
  await waitFor(() =>
    expect(screen.getByRole("button", { name: /^Bildirişlər/ })).toHaveAccessibleName(
      `Bildirişlər, ${before - 1} oxunmamış`,
    ),
  );
});

test("'mark all read' clears the count", async () => {
  renderWithQuery(<NotificationBell className="" />);
  await userEvent.click(await bell());
  await userEvent.click(await screen.findByRole("button", { name: "Hamısını oxunmuş et" }));
  await waitFor(() =>
    expect(screen.getByRole("button", { name: /^Bildirişlər/ })).toHaveAccessibleName(
      "Bildirişlər, 0 oxunmamış",
    ),
  );
});

test("a mention opens the exact comment, marks it read and focuses the anchor", async () => {
  const pkg = mockIds.pkg("pkg_1042");
  const anchor = "comment-0193a000-0000-7000-8011-000000000001";
  const read = vi.fn();
  server.use(
    http.get("*/v1/notifications", () =>
      HttpResponse.json({
        items: [
          {
            id: mockIds.notification(99),
            text: "Rəşad Əliyev sizi qeyd etdi",
            kind: "MENTION",
            package: null,
            created_at: "2026-12-19T08:00:00Z",
            read_at: null,
            link: {
              package_id: pkg,
              package_version: 2,
              comment_id: anchor.slice(8),
              anchor,
              target: { type: "PACKAGE", rule_id: null, field_path: null, task_id: null },
            },
          },
        ],
        unread_count: 1,
        next_cursor: null,
      }),
    ),
    http.post("*/v1/notifications/:id/read", ({ params }) => {
      read(params.id);
      return HttpResponse.json({});
    }),
  );
  const target = document.body.appendChild(document.createElement("li"));
  target.id = anchor;
  target.tabIndex = -1;
  target.scrollIntoView = vi.fn();
  renderWithQuery(<NotificationBell className="" />);
  await userEvent.click(await screen.findByRole("button", { name: "Bildirişlər, 1 oxunmamış" }));
  expect(await screen.findByText("Sizi qeyd etdilər")).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: /Rəşad Əliyev sizi qeyd etdi/ }));
  expect(nav.push).toHaveBeenCalledWith(`/packages/${pkg}#${anchor}`);
  await waitFor(() => expect(read).toHaveBeenCalledWith(mockIds.notification(99)));
  await waitFor(() => expect(target).toHaveFocus());
});
