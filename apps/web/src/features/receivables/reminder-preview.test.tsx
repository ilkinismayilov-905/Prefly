import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, test, vi } from "vitest";
import { useReminderPreview } from "./queries";
import { ReminderPreview } from "./reminder-preview";

let permissions: string[] = ["MANAGE_RECEIVABLES"];
vi.mock("@/features/auth", () => ({ useMe: () => ({ data: { permissions } }) }));
vi.mock("./queries", () => ({ useReminderPreview: vi.fn() }));

const state = (s: object) =>
  vi.mocked(useReminderPreview).mockReturnValue({
    data: undefined,
    error: null,
    isError: false,
    isFetching: false,
    ...s,
  } as ReturnType<typeof useReminderPreview>);

afterEach(() => {
  cleanup();
  permissions = ["MANAGE_RECEIVABLES"];
});

test("hidden without the permission or without an overdue balance", () => {
  state({});
  permissions = ["VIEW"];
  const { container, rerender } = render(<ReminderPreview packageId="p" overdueDays={5} />);
  expect(container).toBeEmptyDOMElement();
  permissions = ["MANAGE_RECEIVABLES"];
  rerender(<ReminderPreview packageId="p" overdueDays={0} />);
  expect(container).toBeEmptyDOMElement();
  rerender(<ReminderPreview packageId="p" overdueDays={undefined} />);
  expect(container).toBeEmptyDOMElement();
});

test("shows the draft only after the click, and says it is not sent", async () => {
  state({});
  render(<ReminderPreview packageId="p" overdueDays={14} />);
  expect(vi.mocked(useReminderPreview).mock.calls.at(-1)?.[1]).toBe(false);
  state({
    data: {
      status: "DRAFT",
      subject: "Mövzu 4000.00 AZN",
      body: "Hörmətli Alfa",
      send_enabled: false,
    },
  });
  await userEvent.click(screen.getByRole("button", { name: "Xatırlatma önizləməsi" }));
  expect(vi.mocked(useReminderPreview).mock.calls.at(-1)?.[1]).toBe(true);
  expect(screen.getByText("Mövzu 4000.00 AZN")).toBeInTheDocument();
  expect(screen.getByText(/Göndərilmir/)).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: /Göndər$/ })).toBeNull();
});

test("a refused preview explains why instead of failing silently", async () => {
  state({});
  render(<ReminderPreview packageId="p" overdueDays={3} />);
  state({
    isError: true,
    error: new Error("Son ödəmə tarixi hələ çatmayıb."),
  });
  await userEvent.click(screen.getByRole("button", { name: "Xatırlatma önizləməsi" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("Son ödəmə tarixi hələ çatmayıb.");
});
