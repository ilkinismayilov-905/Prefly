import { render, screen } from "@testing-library/react";
import { expect, test, vi } from "vitest";
import type { IntakeFile } from "../intake-api";
import { UploadFileList } from "./upload-file-list";

const file = (over: Partial<IntakeFile>): IntakeFile => ({
  id: "f1",
  file_name: "INV-1.pdf",
  size_bytes: 2048,
  sha256: "0".repeat(64),
  detected_mime: "application/pdf",
  pages: 1,
  status: "CLEAN",
  reason: null,
  created_at: "2026-12-19T09:00:00Z",
  ...over,
});

test("quarantined and rejected files show their reason and get no extras; clean ones do", () => {
  render(
    <UploadFileList
      files={[
        file({}),
        file({ id: "f2", file_name: "x.docm", status: "QUARANTINED", reason: "ACTIVE_CONTENT" }),
        file({ id: "f3", file_name: "a.zip", status: "REJECTED", reason: "ARCHIVE_NOT_SUPPORTED" }),
      ]}
      extra={(f) => <button>Seç {f.file_name}</button>}
      onRemove={vi.fn()}
    />,
  );
  expect(screen.getByText("Karantində")).toBeVisible();
  expect(screen.getByText(/aktiv məzmun/)).toBeVisible();
  expect(screen.getByText(/Arxiv faylları dəstəklənmir/)).toBeVisible();
  expect(screen.getAllByText(/qruplaşdırmaya daxil edilmir/)).toHaveLength(2);
  expect(screen.getByRole("button", { name: "Seç INV-1.pdf" })).toBeVisible();
  expect(screen.queryByRole("button", { name: /Seç x.docm|Seç a.zip/ })).toBeNull();
  expect(screen.getByRole("button", { name: "a.zip faylını sil" })).toBeVisible();
});

test("an empty session says so", () => {
  render(<UploadFileList files={[]} />);
  expect(screen.getByText("Hələ fayl seçilməyib.")).toBeVisible();
});
