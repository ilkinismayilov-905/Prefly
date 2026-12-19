import { mockIds } from "@payproof/mocks";
import { server } from "@payproof/mocks/node";
import { screen } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { beforeEach, expect, test } from "vitest";
import { setToken } from "@/lib/auth";
import { renderWithQuery } from "@/test/render";
import { AuditorPanel } from "./auditor-panel";

beforeEach(() => setToken(`mock.${mockIds.user("u1")}`));

const event = (id: string, action: string, message: string) => ({
  id: `0193a000-0000-7000-8009-00000000000${id}`,
  created_at: "2026-11-03T05:12:00Z",
  actor: null,
  action,
  message,
  package: null,
  package_version: null,
  object_type: "package",
  object_id: null,
  details: {},
});
const serve = (items: ReturnType<typeof event>[]) =>
  server.use(http.get("*/v1/audit", () => HttpResponse.json({ items, next_cursor: null })));

test("events are sorted into themes by their audit action; the rest stays in latest changes", async () => {
  serve([
    event("1", "field.corrected", "Sahə əl ilə düzəldildi"),
    event("2", "package.duplicate_dismissed", "Dublikat rədd edildi"),
    event("3", "company.policy_changed", "Siyasət dəyişdi"),
    event("4", "package.approved", "Paket təsdiqləndi"),
  ]);
  renderWithQuery(<AuditorPanel />);
  await screen.findByText(/Son 4 audit hadisəsi/);
  const corrections = screen.getByRole("region", { name: "Əl düzəlişləri" });
  expect(corrections).toHaveTextContent("Sahə əl ilə düzəldildi");
  expect(corrections).not.toHaveTextContent("Dublikat");
  expect(screen.getByRole("region", { name: "Dublikatlar" })).toHaveTextContent(
    "Dublikat rədd edildi",
  );
  expect(screen.getByRole("region", { name: "Qayda və tələb dəyişiklikləri" })).toHaveTextContent(
    "Siyasət dəyişdi",
  );
  expect(screen.getByRole("region", { name: "Son dəyişikliklər" })).toHaveTextContent(
    "Paket təsdiqləndi",
  );
  expect(screen.getByText(/qayda versiyası nömrəsi yoxdur/)).toBeVisible();
});

test("an empty log says so in every list, with no invented events", async () => {
  serve([]);
  renderWithQuery(<AuditorPanel />);
  await screen.findByText(/Son 0 audit hadisəsi/);
  expect(screen.getAllByText("Bu dövrdə hadisə yoxdur.")).toHaveLength(4);
});
