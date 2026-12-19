import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import { FileDropzone } from "./file-dropzone";

test("the dropzone is a keyboard-reachable multi-file input and passes dropped files on", async () => {
  const onFiles = vi.fn();
  render(<FileDropzone onFiles={onFiles} />);
  const input = screen.getByLabelText(/Faylları bura atın/);
  expect(input).toHaveAttribute("multiple");
  await userEvent.tab();
  expect(input).toHaveFocus();
  const a = new File(["a"], "a.pdf", { type: "application/pdf" });
  const b = new File(["b"], "b.pdf", { type: "application/pdf" });
  await userEvent.upload(input, [a, b]);
  expect(onFiles).toHaveBeenCalledWith([a, b]);
});

test("a busy dropzone takes no files", () => {
  render(<FileDropzone onFiles={vi.fn()} busy />);
  expect(screen.getByLabelText(/Faylları bura atın/)).toBeDisabled();
});
