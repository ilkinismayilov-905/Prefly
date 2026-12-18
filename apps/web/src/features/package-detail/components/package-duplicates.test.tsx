import { mockIds } from "@payproof/mocks";
import { screen } from "@testing-library/react";
import { beforeEach, expect, test } from "vitest";
import { setToken } from "@/lib/auth";
import { renderWithQuery } from "@/test/render";
import { PackageDuplicates } from "./package-duplicates";

beforeEach(() => setToken(`mock.${mockIds.user("u1")}`));

test("a package without twins shows nothing", async () => {
  const { container } = renderWithQuery(<PackageDuplicates id={mockIds.pkg("1042")} canEdit />);
  await new Promise((r) => setTimeout(r, 50));
  expect(container).toBeEmptyDOMElement();
  expect(screen.queryByRole("alert")).toBeNull();
});
