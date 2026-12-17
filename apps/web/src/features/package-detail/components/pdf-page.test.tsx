import { ui } from "@payproof/api-client/i18n";
import { act, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { ReactNode } from "react";
import { beforeEach, expect, test, vi } from "vitest";
import PdfPage from "./pdf-page";

// react-pdf needs canvas and a worker; jsdom has neither — capture Document/Page props instead
const captured = vi.hoisted(() => ({
  document: {} as { onLoadError?: () => void; onLoadSuccess?: () => void },
  page: {} as { pageNumber?: number },
}));

vi.mock("react-pdf", () => ({
  pdfjs: { GlobalWorkerOptions: {} },
  Document: (props: {
    children?: ReactNode;
    onLoadError?: () => void;
    onLoadSuccess?: () => void;
  }) => {
    captured.document = props;
    return <div data-testid="document">{props.children}</div>;
  },
  Page: (props: { pageNumber: number }) => {
    captured.page = props;
    return <div data-testid="page" />;
  },
}));

beforeEach(() => {
  captured.document = {};
  captured.page = {};
});

test("load error: alert with retry button; click calls onRetry once", async () => {
  const onRetry = vi.fn();
  render(<PdfPage url="/a.pdf" page={1} width={400} onRetry={onRetry} />);
  act(() => captured.document.onLoadError?.());
  expect(screen.getByRole("alert")).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: ui.retry }));
  expect(onRetry).toHaveBeenCalledTimes(1);
});

test("successful load: no alert, no retry button", () => {
  render(<PdfPage url="/a.pdf" page={1} width={400} onRetry={vi.fn()} />);
  captured.document.onLoadSuccess?.();
  expect(screen.queryByRole("alert")).toBeNull();
  expect(screen.queryByRole("button", { name: ui.retry })).toBeNull();
});

test("the page prop reaches Page as pageNumber", () => {
  render(<PdfPage url="/a.pdf" page={3} width={400} onRetry={vi.fn()} />);
  expect(captured.page.pageNumber).toBe(3);
});
