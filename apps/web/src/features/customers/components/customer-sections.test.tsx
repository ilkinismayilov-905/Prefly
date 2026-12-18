import { mockIds } from "@payproof/mocks";
import { server } from "@payproof/mocks/node";
import { http, HttpResponse } from "msw";
import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, test } from "vitest";
import { setToken } from "@/lib/auth";
import { renderWithQuery } from "@/test/render";
import { CustomerHistory, NotConnectedSection, RelatedPackages } from "./customer-sections";

beforeEach(() => setToken(`mock.${mockIds.user("u1")}`));

const historyUrl = "*/v1/customers/:customer_id/history";
const event = (over: Record<string, unknown>) => ({
  id: "e1",
  at: "2026-03-01T10:00:00Z",
  actor: null,
  action: "created",
  changes: [],
  ...over,
});

test("history lists actor, system, and change lines", async () => {
  server.use(
    http.get(historyUrl, () =>
      HttpResponse.json({
        items: [
          event({
            id: "e2",
            action: "updated",
            actor: { id: "u1", full_name: "Aysel M." },
            changes: [
              { field: "contact_name", before: null, after: "Rəşad" },
              { field: "unknown_field", before: "a", after: "b" },
            ],
          }),
          event({ id: "e1" }),
        ],
      }),
    ),
  );
  renderWithQuery(<CustomerHistory customerId="c1" />);
  expect(await screen.findByRole("heading", { level: 2, name: "Tarixçə" })).toBeInTheDocument();
  await screen.findByText("Müştəri yaradıldı");
  const items = screen.getAllByRole("listitem").filter((li) => li.querySelector("time"));
  expect(items).toHaveLength(2);
  expect(within(items[0]!).getByText("Profil dəyişdi")).toBeInTheDocument();
  expect(within(items[0]!).getByText(/Aysel M\./)).toBeInTheDocument();
  expect(within(items[0]!).getByText("Əlaqə şəxsi: boş → Rəşad")).toBeInTheDocument();
  expect(within(items[0]!).getByText("unknown_field: a → b")).toBeInTheDocument();
  expect(within(items[1]!).getByText("Müştəri yaradıldı")).toBeInTheDocument();
  expect(within(items[1]!).getByText(/Sistem/)).toBeInTheDocument();
});

test("history empty state", async () => {
  server.use(http.get(historyUrl, () => HttpResponse.json({ items: [] })));
  renderWithQuery(<CustomerHistory customerId="c1" />);
  expect(await screen.findByText("Hələ tarixçə yoxdur.")).toBeInTheDocument();
});

test("history error offers retry that recovers", async () => {
  server.use(
    http.get(historyUrl, () => HttpResponse.json({ code: "INTERNAL" }, { status: 500 }), {
      once: true,
    }),
    http.get(historyUrl, () => HttpResponse.json({ items: [event({})] })),
  );
  renderWithQuery(<CustomerHistory customerId="c1" />);
  await userEvent.click(await screen.findByRole("button", { name: /yenidən|təkrar/i }));
  expect(await screen.findByText("Müştəri yaradıldı")).toBeInTheDocument();
});

const pkg = (id: string, invoice: string, status: string) => ({
  id,
  invoice_number: invoice,
  status,
  version: 1,
});

test("related packages link to detail and to the filtered list", async () => {
  server.use(
    http.get("*/v1/packages", () =>
      HttpResponse.json({
        items: [pkg("p1", "INV-1", "NEEDS_FIX"), pkg("p2", "INV-2", "APPROVED_READY")],
        total_count: 2,
      }),
    ),
  );
  renderWithQuery(<RelatedPackages customerId="c1" />);
  const link = await screen.findByRole("link", { name: "INV-1" });
  expect(link).toHaveAttribute("href", "/packages/p1");
  expect(screen.getByRole("link", { name: "INV-2" })).toHaveAttribute("href", "/packages/p2");
  expect(screen.getByRole("link", { name: "Bütün paketlər" })).toHaveAttribute(
    "href",
    "/packages?customer_id=c1",
  );
  expect(screen.getByRole("heading", { level: 2, name: "Əlaqəli paketlər" })).toBeInTheDocument();
});

test("related packages empty state", async () => {
  server.use(http.get("*/v1/packages", () => HttpResponse.json({ items: [], total_count: 0 })));
  renderWithQuery(<RelatedPackages customerId="c1" />);
  expect(await screen.findByText("Bu müştərinin paketi yoxdur.")).toBeInTheDocument();
  expect(screen.queryByRole("link")).not.toBeInTheDocument();
});

test("not connected section shows title, label and body only", () => {
  renderWithQuery(
    <NotConnectedSection title="Uçot" body="Uçot inteqrasiyası hazırda aktiv deyil." />,
  );
  expect(screen.getByRole("heading", { level: 2, name: "Uçot" })).toBeInTheDocument();
  expect(screen.getByText("Hələ qoşulmayıb")).toBeInTheDocument();
  expect(screen.getByText("Uçot inteqrasiyası hazırda aktiv deyil.")).toBeInTheDocument();
  expect(screen.queryByRole("button")).not.toBeInTheDocument();
});
