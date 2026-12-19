import { render, screen } from "@testing-library/react";
import { expect, test } from "vitest";
import { operatorLinks } from "../operator-links";
import { OperatorPanel } from "./operator-panel";

const ID = "0193a000-0000-7000-8001-000000000001";

test("links reuse the registry filter keys with my user id", () => {
  expect(operatorLinks(ID)).toEqual({
    mine: `/packages?owner_id=${ID}`,
    fix: `/packages?status=NEEDS_FIX&owner_id=${ID}&sort=-problem_age`,
    recent: `/packages?status=PROCESSING,NEEDS_REVIEW&owner_id=${ID}`,
    overdue: `/tasks?assignee=${ID}`,
  });
});

test("the four destinations are links inside a labelled region", () => {
  render(<OperatorPanel userId={ID} />);
  const region = screen.getByRole("region", { name: "Mənim işim" });
  expect(region).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "Mənə aid paketlər" })).toHaveAttribute(
    "href",
    `/packages?owner_id=${ID}`,
  );
  expect(screen.getAllByRole("link")).toHaveLength(4);
  // no metrics → no count is invented
  expect(screen.queryByText(/gecikmiş tapşırıq,/)).toBeNull();
});

test("overdue counts come from the server; zero says so in words", () => {
  const { rerender } = render(
    <OperatorPanel userId={ID} overdue={{ task_count: 3, package_count: 2 }} />,
  );
  expect(screen.getByText("Şirkətdə 3 gecikmiş tapşırıq, 2 paket")).toBeVisible();
  rerender(<OperatorPanel userId={ID} overdue={{ task_count: 0, package_count: 0 }} />);
  expect(screen.getByText("Gecikmiş tapşırıq yoxdur.")).toBeVisible();
});
