import { ApiError, type SubscribeEventsOptions } from "@payproof/api-client";
import { act, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import { renderHookWithQuery, renderWithQuery, testQueryClient } from "@/test/render";
import { useLiveUpdates } from "./live";
import { LiveStatusBanner } from "./live-status-banner";

const sub = vi.hoisted(() => ({ options: undefined as SubscribeEventsOptions | undefined }));
vi.mock("@payproof/api-client", async (original) => ({
  ...(await original<typeof import("@payproof/api-client")>()),
  subscribeEvents: (options: SubscribeEventsOptions) => {
    sub.options = options;
    return vi.fn();
  },
}));

test("the banner shows while the stream is down; refresh refetches, reconnecting hides it", async () => {
  const client = testQueryClient();
  const refetch = vi.spyOn(client, "refetchQueries");
  renderHookWithQuery(() => useLiveUpdates(), client);
  renderWithQuery(<LiveStatusBanner />, client);
  expect(screen.queryByRole("status")).not.toBeInTheDocument();

  act(() => sub.options!.onError!(new ApiError("NETWORK_ERROR", "x", 0)));
  expect(await screen.findByText("Canlı bağlantı kəsildi")).toBeVisible();
  await userEvent.click(screen.getByRole("button", { name: "İndi yenilə" }));
  expect(refetch).toHaveBeenCalledWith({ type: "active" });

  act(() => sub.options!.onOpen!());
  await waitFor(() => expect(screen.queryByText("Canlı bağlantı kəsildi")).not.toBeInTheDocument());
});
