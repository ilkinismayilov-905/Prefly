import { mockIds } from "@payproof/mocks";
import { waitFor } from "@testing-library/react";
import { beforeEach, expect, test, vi } from "vitest";
import { setToken } from "@/lib/auth";
import { renderHookWithQuery } from "@/test/render";
import { useAdvanceTask } from "./mutations";
import { useTasks } from "./queries";

const toast = vi.hoisted(() => ({ info: vi.fn(), success: vi.fn(), warning: vi.fn() }));
vi.mock("sonner", () => ({ toast }));
beforeEach(() => {
  setToken(`mock.${mockIds.user("u1")}`);
  Object.values(toast).forEach((f) => f.mockClear());
});

test("taking a task says so even when the row unmounts before the lists have refetched", async () => {
  const { result, unmount } = renderHookWithQuery(() => ({
    tasks: useTasks({ status: "OPEN", assignee: "" }),
    advance: useAdvanceTask(),
  }));
  await waitFor(() => expect(result.current.tasks.data?.items.length).toBeGreaterThan(0));
  const task = result.current.tasks.data!.items[0]!;

  // a per-call callback would be dropped here: the component that passed it is gone
  result.current.advance.mutate({ task, status: "IN_PROGRESS" });
  unmount();

  await waitFor(() => expect(toast.info).toHaveBeenCalledWith(`${task.number} icraya götürüldü.`));
});
