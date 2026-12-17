import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import { CompactItem, CompactList } from "./compact-list";
import { FilterPanel } from "./filter-panel";

test("FilterPanel is a labelled group and clears through the shared button", async () => {
  const clear = vi.fn();
  render(
    <FilterPanel label="Paket filtrləri" onClear={clear}>
      <input aria-label="Axtarış" />
    </FilterPanel>,
  );
  const group = screen.getByRole("group", { name: "Paket filtrləri" });
  expect(group).toContainElement(screen.getByLabelText("Axtarış"));
  await userEvent.click(screen.getByRole("button", { name: "Filtrləri təmizlə" }));
  expect(clear).toHaveBeenCalledOnce();
});

test("FilterPanel without onClear shows no clear button", () => {
  render(<FilterPanel label="Filtrlər">x</FilterPanel>);
  expect(screen.queryByRole("button")).not.toBeInTheDocument();
});

test("CompactList rows are one link each, with title, aside and meta", () => {
  render(
    <CompactList label="Paketlər">
      <CompactItem
        href="/packages/1"
        title="INV-1042"
        aside="3 gün"
        meta="Kontur · 12 000,00 AZN"
      />
    </CompactList>,
  );
  const list = screen.getByRole("list", { name: "Paketlər" });
  expect(list).toContainElement(screen.getByRole("link", { name: "INV-1042" }));
  expect(screen.getByRole("link", { name: "INV-1042" })).toHaveAttribute("href", "/packages/1");
  expect(screen.getByText("3 gün")).toBeInTheDocument();
  expect(screen.getByText(/Kontur/)).toBeInTheDocument();
});
