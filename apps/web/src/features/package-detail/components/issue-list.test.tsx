import type { Schemas } from "@payproof/api-client";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import { IssueList } from "./issue-list";

type Pkg = Schemas["PackageDetail"];
type Check = Schemas["CheckResult"];

const check = (over: Partial<Check>): Check =>
  ({
    rule_id: "R-007",
    title: "Məcburi təhvil sənədi",
    outcome: "FAIL",
    cascade: false,
    message: "Təhvil sənədi yoxdur.",
    evidence: [],
    fix_hint: "upload_delivery",
    data: {},
    ...over,
  }) as Check;

const pkgOf = (checks: Check[], over: Partial<Pkg> = {}) =>
  ({
    requirement_set: { version: 2 },
    permissions: { can_edit: true },
    tasks: [],
    documents: [
      {
        id: "d1",
        type: "invoice",
        current: { id: "v1", version_no: 1, file_name: "INV.pdf" },
        history: [],
      },
    ],
    fields: [],
    link: { confirmed: false },
    comparison: { rows: [] },
    checks,
    ...over,
  }) as unknown as Pkg;

const setup = (pkg: Pkg, selected: string | null, extra: { onTask?: () => void } = {}) => {
  const props = { onSelect: vi.fn(), onSource: vi.fn(), onFix: vi.fn(), ...extra };
  const view = render(<IssueList pkg={pkg} selected={selected} {...props} />);
  return { ...props, ...view };
};

test("blocking results come first (FAIL before UNKNOWN); cascade and passed fold away", () => {
  const pkg = pkgOf([
    check({ rule_id: "R-002", outcome: "UNKNOWN", title: "Sifariş" }),
    check({ rule_id: "R-005", outcome: "UNKNOWN", cascade: true, title: "Qiymət" }),
    check({ rule_id: "R-007" }),
    check({ rule_id: "R-009", outcome: "PASS", title: "Cəm" }),
  ]);
  setup(pkg, null);
  const region = screen.getByRole("region", { name: "Uyğunsuzluqlar" });
  const toggles = within(region).getAllByRole("button", { expanded: false });
  expect(toggles.map((b) => b.textContent)).toEqual([
    expect.stringMatching(/Uyğunsuz.*R-007/),
    expect.stringMatching(/Naməlum.*R-002/),
  ]);
  expect(region.querySelectorAll("details")).toHaveLength(2);
});

test("opening an issue shows its sources and the server's fix; the source opens evidence", async () => {
  const evidence = { document_version_id: "v1", page: 2, quote: "Sifariş №: —", bbox: null };
  const pkg = pkgOf([check({ evidence: [evidence] })]);
  const { onFix, onSource, onSelect } = setup(pkg, "R-007");
  await userEvent.click(screen.getByRole("button", { name: /R-007/, expanded: true }));
  expect(onSelect).toHaveBeenCalledWith(null);
  await userEvent.click(screen.getByRole("button", { name: /Faktura.*2/ }));
  expect(onSource).toHaveBeenCalledWith({ evidence, label: "R-007 Məcburi təhvil sənədi" });
  await userEvent.click(screen.getByRole("button", { name: "Təhvil sənədi yüklə" }));
  expect(onFix).toHaveBeenCalledWith("upload_delivery", expect.anything());
});

test("without sources or values the issue says so instead of inventing them", () => {
  setup(pkgOf([check({})]), "R-007");
  expect(screen.getByText("Mənbə istinadı yoxdur.", { exact: false })).toBeInTheDocument();
});

test("a role that may not edit gets no fix button and no task button", () => {
  setup(pkgOf([check({})], { permissions: { can_edit: false } as Pkg["permissions"] }), "R-007");
  expect(screen.queryByRole("button", { name: "Təhvil sənədi yüklə" })).toBeNull();
  expect(screen.queryByRole("button", { name: "Tapşırıq yarat" })).toBeNull();
});

test("a check without a task offers one; with an open task it shows who has it", async () => {
  const onTask = vi.fn();
  const pkg = pkgOf([check({})]);
  const { rerender } = setup(pkg, "R-007", { onTask });
  await userEvent.click(screen.getByRole("button", { name: "Tapşırıq yarat" }));
  expect(onTask).toHaveBeenCalledWith(pkg.checks[0]);
  const withTask = pkgOf(pkg.checks, {
    tasks: [
      {
        number: "T-120",
        rule_id: "R-007",
        status: "IN_PROGRESS",
        step: "Aktı yükləyin.",
        assignee: { full_name: "Elvin Qasımov" },
      },
    ] as unknown as Pkg["tasks"],
  });
  rerender(
    <IssueList
      pkg={withTask}
      selected="R-007"
      onSelect={vi.fn()}
      onSource={vi.fn()}
      onFix={vi.fn()}
      onTask={onTask}
    />,
  );
  expect(screen.getByRole("link", { name: "T-120 · Elvin Qasımov · İcrada" })).toHaveAttribute(
    "href",
    "/tasks",
  );
  expect(screen.queryByRole("button", { name: "Tapşırıq yarat" })).toBeNull();
});

test("no blocking result: nothing is invented, the passed list is open", () => {
  const pkg = pkgOf([check({ outcome: "PASS", fix_hint: null })]);
  setup(pkg, null);
  expect(
    screen.getByRole("region", { name: "Uyğunsuzluqlar" }).querySelector("details"),
  ).toHaveAttribute("open");
});
