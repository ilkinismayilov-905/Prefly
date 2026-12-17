import { mockIds } from "@payproof/mocks";
import { server } from "@payproof/mocks/node";
import { fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { beforeEach, expect, test, vi } from "vitest";
import { setToken } from "@/lib/auth";
import { renderWithQuery } from "@/test/render";
import { bboxStyle, ImageSource, SourceFile } from "./source-file";

// react-pdf needs canvas and a worker; jsdom has neither — stand in for the page renderer
vi.mock("./pdf-page", () => ({
  default: ({ url, page }: { url: string; page: number }) => (
    <div data-testid="pdf">{`${url}#${page}`}</div>
  ),
}));

beforeEach(() => setToken(`mock.${mockIds.user("u1")}`));

test("normalised bbox → percentage box on the page", () => {
  expect(bboxStyle([0.1, 0.25, 0.5, 0.05])).toEqual({
    left: "10%",
    top: "25%",
    width: "50%",
    height: "5%",
  });
});

test("a PDF version: fetches the signed link, then renders that page", async () => {
  renderWithQuery(
    <SourceFile
      versionId={mockIds.version("pkg_1044", "invoice", 1)}
      fileName="INV-1044.pdf"
      page={1}
      bbox={null}
    />,
  );
  expect(await screen.findByTestId("pdf")).toHaveTextContent(/mock-files.*#1$/);
});

test("the highlight is positioned against the page itself, not the scrolling box around it", async () => {
  renderWithQuery(
    <SourceFile
      versionId={mockIds.version("pkg_1044", "invoice", 1)}
      fileName="INV-1044.pdf"
      page={1}
      bbox={[0.1, 0.1, 0.2, 0.05]}
    />,
  );
  const pdf = await screen.findByTestId("pdf");
  const box = screen.getByTestId("bbox").parentElement!;
  expect(box).toBe(pdf.parentElement); // same page box: percentages follow the page
  expect(box).toHaveClass("relative");
  expect(box).not.toHaveClass("overflow-auto");
});

test("an image scan is shown as an image, with the highlight box over it", async () => {
  render(
    <ImageSource url="https://x/scan.png" fileName="TS-5531.png" bbox={[0.2, 0.4, 0.3, 0.1]} />,
  );
  expect(screen.getByRole("img", { name: "TS-5531.png" })).toHaveAttribute(
    "src",
    "https://x/scan.png",
  );
  expect(screen.getByTestId("bbox")).toHaveStyle({ left: "20%", top: "40%" });
});

test("anything but a PDF is shown as an image (scans: png, jpg, webp …)", async () => {
  renderWithQuery(
    <SourceFile
      versionId={mockIds.version("pkg_1047", "invoice", 1)}
      fileName="INV-1047_scan.webp"
      page={1}
      bbox={null}
    />,
  );
  expect(await screen.findByRole("img", { name: "INV-1047_scan.webp" })).toBeInTheDocument();
});

test("a signed link that fails to load says so and offers a retry that fetches it again", async () => {
  server.use(
    http.get("*/v1/documents/versions/:id/file", () => HttpResponse.json({}, { status: 500 }), {
      once: true,
    }),
  );
  renderWithQuery(
    <SourceFile
      versionId={mockIds.version("pkg_1044", "invoice", 1)}
      fileName="INV-1044.pdf"
      page={1}
      bbox={null}
    />,
  );
  expect(await screen.findByRole("alert")).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "Yenidən cəhd edin" }));
  expect(await screen.findByTestId("pdf")).toBeInTheDocument();
});

test("an image that cannot be displayed offers a retry", async () => {
  const onRetry = vi.fn();
  render(
    <ImageSource url="https://x/gone.png" fileName="gone.png" bbox={null} onRetry={onRetry} />,
  );
  fireEvent.error(screen.getByRole("img", { name: "gone.png" }));
  expect(screen.getByRole("alert")).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "Yenidən cəhd edin" }));
  expect(onRetry).toHaveBeenCalledOnce();
  expect(screen.getByRole("img", { name: "gone.png" })).toBeInTheDocument(); // tried again
});
