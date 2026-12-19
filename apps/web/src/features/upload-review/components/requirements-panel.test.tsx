import type { Schemas } from "@payproof/api-client";
import { render, screen, within } from "@testing-library/react";
import { expect, test } from "vitest";
import { RequirementsPanel } from "./requirements-panel";

const group = (over: Partial<Schemas["UploadProposedGroup"]> = {}) => ({
  invoice_file_id: "i1",
  links: [],
  invoice_number: null,
  po_number: null,
  invoice_date: null,
  customer_id: "c1",
  customer_candidates: [],
  rule_set_version: 3,
  missing: [{ item: "ORDER" as const, stage: "APPROVAL" as const }],
  package_id: null,
  ...over,
});
const choice = { customer: "c1", owner: "", order: "", delivery: "" };

test("creation and approval needs are two separately labelled lists", () => {
  render(<RequirementsPanel group={group()} choice={choice} />);
  const create = screen.getByRole("region", { name: "Yaratmaq üçün məcburi" });
  expect(within(create).getByText("Müştəri: var")).toBeVisible();
  expect(within(create).getByText("Məsul şəxs: yoxdur")).toBeVisible();
  const approval = screen.getByRole("region", { name: "Təsdiq üçün tələb olunur" });
  expect(within(approval).getByText("Sifariş: yoxdur")).toBeVisible();
  expect(within(approval).getByText(/təsdiq bloklanacaq/)).toBeVisible();
  expect(within(create).queryByText(/Sifariş/)).toBeNull();
});

test("another customer than the proposed one makes approval needs unknown, not guessed", () => {
  render(<RequirementsPanel group={group()} choice={{ ...choice, customer: "c2" }} />);
  expect(screen.getByText(/hələ bəlli deyil/)).toBeVisible();
  expect(screen.queryByText("Sifariş: yoxdur")).toBeNull();
});
