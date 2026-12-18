import type { Schemas } from "@payproof/api-client";
import { render, screen } from "@testing-library/react";
import { expect, test } from "vitest";
import { FieldDetails } from "./field-meta";

const field = {
  confidence: 0.874,
  source_type: "manual",
  adapter_version: null,
  previous_value: "PO-3?7",
  corrected_by: { id: "u", full_name: "Aygün Məmmədova", title: "Operator", role: "operator" },
  correction_reason: "Skanda rəqəm 9-dur",
} as Schemas["ExtractedField"];

test("a corrected field shows reliability, source, previous value, who and why", () => {
  render(<FieldDetails field={field} />);
  expect(screen.getByText("Etibarlılıq").parentElement).toHaveTextContent("87%");
  expect(screen.getByText("Əl ilə daxil edilib")).toBeInTheDocument();
  expect(screen.getByText("PO-3?7")).toBeInTheDocument();
  expect(screen.getByText("Aygün Məmmədova")).toBeInTheDocument();
  expect(screen.getByText("Skanda rəqəm 9-dur")).toBeInTheDocument();
});

test("null confidence is 'not evaluated', never 0%", () => {
  render(<FieldDetails field={{ ...field, confidence: null, adapter_version: "mock@1" }} />);
  expect(screen.getByText("Qiymətləndirilməyib")).toBeInTheDocument();
  expect(screen.getByText("mock@1")).toBeInTheDocument();
  expect(screen.queryByText("0%")).not.toBeInTheDocument();
});
