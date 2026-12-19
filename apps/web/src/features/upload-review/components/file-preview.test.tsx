import { render, screen } from "@testing-library/react";
import { expect, test } from "vitest";
import { FilePreview } from "./file-preview";

test("a PDF gets no preview", () => {
  const { container } = render(
    <FilePreview file={new File(["x"], "a.pdf", { type: "application/pdf" })} name="a.pdf" />,
  );
  expect(screen.getByText("Bu fayl üçün önbaxış göstərilmir.")).toBeVisible();
  expect(container.querySelector("img")).toBeNull();
});

test("an image is previewed from the local file", async () => {
  render(<FilePreview file={new File(["x"], "a.png", { type: "image/png" })} name="a.png" />);
  expect(await screen.findByRole("img", { name: "a.png önbaxışı" })).toBeVisible();
});
