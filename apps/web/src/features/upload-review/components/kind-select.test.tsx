import type { Schemas } from "@payproof/api-client";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import { KindSelect } from "./kind-select";

const file = (over: Partial<Schemas["UploadClassifiedFile"]> = {}) => ({
  file_id: "f1",
  file_name: "scan.pdf",
  kind: "UNKNOWN" as const,
  kind_source: null,
  suggested_kind: null,
  confidence: null,
  package_id: null,
  ...over,
});

test("an unknown file stays unknown until a person chooses; a suggestion is not applied", async () => {
  const onChange = vi.fn();
  render(<KindSelect file={file({ suggested_kind: "ORDER" })} onChange={onChange} />);
  const select = screen.getByLabelText("Sənəd növü: scan.pdf");
  expect(select).toHaveDisplayValue("Naməlum");
  expect(select).toHaveAccessibleDescription(/Süni intellekt təklifi: Sifariş.*Təsdiqlənməyib/);
  expect(onChange).not.toHaveBeenCalled();
  await userEvent.selectOptions(select, "Faktura");
  expect(onChange).toHaveBeenCalledWith("INVOICE");
});

test("an unclassified file offers a placeholder; a recognised one names its source", () => {
  const { rerender } = render(<KindSelect file={file({ kind: null })} onChange={vi.fn()} />);
  expect(screen.getByLabelText(/Sənəd növü/)).toHaveDisplayValue("Növü seçin…");
  rerender(
    <KindSelect file={file({ kind: "INVOICE", kind_source: "FILE_NAME" })} onChange={vi.fn()} />,
  );
  expect(screen.getByLabelText(/Sənəd növü/)).toHaveAccessibleDescription("Tanındı: fayl adından.");
});

test("a file already in a package cannot be changed", () => {
  render(<KindSelect file={file({ kind: "ORDER", package_id: "p1" })} onChange={vi.fn()} />);
  expect(screen.getByLabelText(/Sənəd növü/)).toBeDisabled();
});
