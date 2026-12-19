import type { Schemas } from "@payproof/api-client";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import { GroupChoices } from "./group-choices";

const file = (id: string, kind: Schemas["UploadDocumentKind"]) => ({
  file_id: id,
  file_name: `${id}.pdf`,
  kind,
  kind_source: null,
  suggested_kind: null,
  confidence: null,
  package_id: null,
});
const empty = { customer: "", owner: "", order: "", delivery: "" };

test("an order picked by another group is not offered; order and delivery stay optional", async () => {
  const onChange = vi.fn();
  render(
    <GroupChoices
      files={[file("o1", "ORDER"), file("o2", "ORDER"), file("d1", "UNKNOWN")]}
      customers={[{ id: "c1", label: "A MMC" }]}
      users={[{ id: "u1", label: "Aygün" }]}
      choice={empty}
      taken={new Set(["o2"])}
      onChange={onChange}
    />,
  );
  expect(screen.getByLabelText("Sifariş faylı (istəyə bağlı)")).toHaveDisplayValue("Seçilməyib");
  expect(screen.queryByRole("option", { name: "o2.pdf" })).toBeNull();
  expect(screen.queryByRole("option", { name: "d1.pdf" })).toBeNull(); // unknown is never offered
  await userEvent.selectOptions(screen.getByLabelText("Müştəri"), "A MMC");
  expect(onChange).toHaveBeenCalledWith({ ...empty, customer: "c1" });
});
