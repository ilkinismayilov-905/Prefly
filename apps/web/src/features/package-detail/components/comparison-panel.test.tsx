import type { Schemas } from "@payproof/api-client";
import { mockIds } from "@payproof/mocks";
import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, test, vi } from "vitest";
import { setToken } from "@/lib/auth";
import { renderWithQuery } from "@/test/render";
import { usePackage } from "../queries";
import { ComparisonPanel } from "./comparison-panel";

beforeEach(() => setToken(`mock.${mockIds.user("u1")}`));

function Of({ id, onEvidence }: { id: string; onEvidence: (...a: unknown[]) => void }) {
  const pkg = usePackage(id).data;
  return pkg ? <ComparisonPanel pkg={pkg} onEvidence={onEvidence} /> : null;
}

test("INV-1044: the unit price differs from the order — icon, colour and words", async () => {
  renderWithQuery(<Of id={mockIds.pkg("pkg_1044")} onEvidence={vi.fn()} />);
  const table = await screen.findByRole("table", { name: "Müqayisə: faktura · sifariş · təhvil" });
  expect(
    within(table)
      .getAllByRole("columnheader")
      .map((h) => h.textContent),
  ).toEqual(["Sahə", "Faktura", "Sifariş", "Təhvil"]);
  expect(
    within(table).getByRole("rowheader", { name: "KY-10 · Kərə yağı 82%, 10 kq blok" }),
  ).toBeInTheDocument();
  const price = within(table).getByRole("cell", { name: /^110,00 AZN.*uyğunsuz/ });
  expect(price).toHaveClass("bg-danger-bg");
  expect(price.querySelector("svg[aria-hidden='true']")).not.toBeNull();
  expect(within(table).getByRole("cell", { name: /^100,00 AZN/ })).not.toHaveClass("bg-danger-bg");
  expect(within(table).getAllByRole("cell", { name: "50" }).length).toBeGreaterThan(0); // quantities formatted
});

test("'Mənbəyə bax' hands the cell's evidence to the viewer", async () => {
  const onEvidence = vi.fn();
  renderWithQuery(<Of id={mockIds.pkg("pkg_1044")} onEvidence={onEvidence} />);
  await userEvent.click(
    await screen.findByRole("button", { name: "Mənbəyə bax: KY-10 Vahid qiymət (Faktura)" }),
  );
  expect(onEvidence).toHaveBeenCalledWith(
    expect.objectContaining({ quote: "Kərə yağı 82%, 10 kq blok — 50 blok × 110,00", page: 1 }),
    "KY-10 Vahid qiymət",
  );
});

function Fields({
  patch,
}: {
  patch?: (f: Schemas["ExtractedField"]) => Schemas["ExtractedField"];
}) {
  const pkg = usePackage(mockIds.pkg("pkg_1047")).data;
  const onEvidence = vi.fn();
  return pkg ? (
    <ComparisonPanel
      pkg={patch ? { ...pkg, fields: pkg.fields.map(patch) } : pkg}
      onEvidence={onEvidence}
    />
  ) : null;
}

test("INV-1047: the review filter keeps only fields that need review", async () => {
  renderWithQuery(<Fields />);
  const table = await screen.findByRole("table");
  expect(within(table).getAllByRole("row").length).toBeGreaterThan(3);
  expect(within(table).getByText("oxunmur")).toBeInTheDocument(); // icon + reason label

  const filter = screen.getByRole("checkbox", { name: "Yalnız yoxlama tələb edən sahələr" });
  await userEvent.click(filter);
  expect(within(table).getAllByRole("rowheader")).toHaveLength(1);
  expect(within(table).getByRole("rowheader")).toHaveTextContent("Sifariş № (PO)");
  await userEvent.click(filter);
  expect(within(table).getAllByRole("rowheader").length).toBeGreaterThan(1);
});

test("the review filter says so when nothing needs review", async () => {
  renderWithQuery(
    <Fields patch={(f) => ({ ...f, review_status: "EXTRACTED", review_reason: null })} />,
  );
  await userEvent.click(
    await screen.findByRole("checkbox", { name: "Yalnız yoxlama tələb edən sahələr" }),
  );
  expect(screen.getByText("Yoxlama tələb edən sahə yoxdur.")).toBeInTheDocument();
});

test("Enter and Space on a focused cell open its source", async () => {
  const onEvidence = vi.fn();
  renderWithQuery(<Of id={mockIds.pkg("pkg_1044")} onEvidence={onEvidence} />);
  const cell = await screen.findByRole("cell", { name: /^110,00 AZN.*uyğunsuz/ });
  expect(cell).toHaveAttribute("tabindex", "0");
  expect(cell).toHaveAccessibleDescription("Mənbəni aç: KY-10 Vahid qiymət (Faktura)");
  cell.focus();
  await userEvent.keyboard("{Enter}");
  expect(onEvidence).toHaveBeenCalledTimes(1);
  await userEvent.keyboard(" ");
  expect(onEvidence).toHaveBeenCalledTimes(2);
  expect(onEvidence).toHaveBeenLastCalledWith(
    expect.objectContaining({ page: 1 }),
    "KY-10 Vahid qiymət",
  );
});

test("a corrected field carries the manual-confirmation marker", async () => {
  renderWithQuery(
    <Fields
      patch={(f) => ({
        ...f,
        review_status: "CORRECTED",
        review_reason: null,
        source_type: "manual",
      })}
    />,
  );
  expect((await screen.findAllByText("Əl ilə təsdiqlənib")).length).toBeGreaterThan(0);
  expect(screen.queryByText("oxunmur")).not.toBeInTheDocument();
});

test("an unconfirmed order column says so; the two-ways-to-fix note is shown", async () => {
  renderWithQuery(<Of id={mockIds.pkg("pkg_1042")} onEvidence={vi.fn()} />);
  expect(
    await screen.findByRole("columnheader", { name: "Sifariş (təsdiqlənməyib)" }),
  ).toBeInTheDocument();
  expect(screen.getByText(/İki fərqli düzəliş yolu:/)).toBeInTheDocument();
});
