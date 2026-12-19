import type { Schemas } from "@payproof/api-client";
import { defineTexts } from "@payproof/api-client/i18n";

type Status = Schemas["ImportItemStatus"];
type Reason = Schemas["ImportItemReason"];
/** Reasons only a bulk import adds; scan reasons come from the upload texts. */
type ImportOnlyReason = Exclude<Reason, Schemas["UploadScanReason"]>;

/** Import center (W-40): batch counters and the item list. */
export const batchText = defineTexts({
  az: {
    notice:
      "İdxal yalnız paket yaradır. Paketi təsdiqləmir və ixrac etmir — bunu məsul şəxs paket səhifəsində edir.",
    countersLabel: "İdxal nəticələri",
    counter: {
      processing: "Emal olunur",
      ready: "Paket yaradıldı",
      duplicate: "Dublikat",
      needs_review: "Baxış tələb olunur",
      failed: "Uğursuz",
      queued: "Növbədə",
      cancelled: "Ləğv edildi",
    },
    total: (done: number, total: number) => `${done} / ${total} fayl işlənib`,
    caption: "İdxal edilən fayllar",
    empty: "Bu idxalda fayl yoxdur.",
    col: { file: "Fayl", status: "Vəziyyət", reason: "Səbəb", package: "Paket" },
    archive: (name: string) => `${name} arxivindən`,
    openPackage: "Paketi aç",
    noReason: "—",
    status: {
      QUEUED: "Növbədə",
      PROCESSING: "Emal olunur",
      READY: "Paket yaradıldı",
      DUPLICATE: "Dublikat",
      NEEDS_REVIEW: "Baxış tələb olunur",
      FAILED: "Uğursuz",
      CANCELLED: "Ləğv edildi",
    } satisfies Record<Status, string>,
    reason: {
      ARCHIVE_CORRUPT: "Arxiv zədələnib.",
      ARCHIVE_TOO_LARGE: "Arxiv çox böyükdür.",
      EMPTY_ARCHIVE: "Arxivdə fayl yoxdur.",
      PATH_TRAVERSAL: "Arxivdə təhlükəli fayl yolu var.",
      SYMLINK: "Arxivdə simvolik keçid var.",
      NESTED_ARCHIVE: "Arxiv içində arxiv dəstəklənmir.",
      TOO_MANY_FILES: "Arxivdə fayl sayı həddi aşır.",
      TOTAL_TOO_LARGE: "Arxivin açılmış ölçüsü həddi aşır.",
      ENTRY_TOO_LARGE: "Arxivdəki fayl çox böyükdür.",
      COMPRESSION_RATIO: "Arxiv şübhəli dərəcədə sıxılıb.",
      TIME_BUDGET: "Arxivin açılması çox vaxt aldı.",
      DUPLICATE_NAME: "Arxivdə eyni adlı fayllar var.",
      ENCRYPTED_ENTRY: "Arxivdəki fayl parolla qorunur.",
      DUPLICATE_INVOICE: "Bu faktura artıq paketdədir — yeni paket yaradılmadı.",
      NOT_AN_INVOICE: "Fayl faktura kimi tanınmadı — əl ilə baxın.",
      PROCESSING_ERROR: "Emal zamanı xəta baş verdi. Yenidən cəhd edə bilərsiniz.",
    } satisfies Record<ImportOnlyReason, string>,
  },
  en: {
    notice:
      "Import only creates packages. It does not approve or export them — the responsible person does that on the package page.",
    countersLabel: "Import results",
    counter: {
      processing: "Processing",
      ready: "Package created",
      duplicate: "Duplicate",
      needs_review: "Needs review",
      failed: "Failed",
      queued: "Queued",
      cancelled: "Cancelled",
    },
    total: (done, total) => `${done} / ${total} files processed`,
    caption: "Imported files",
    empty: "This import has no files.",
    col: { file: "File", status: "Status", reason: "Reason", package: "Package" },
    archive: (name) => `from archive ${name}`,
    openPackage: "Open package",
    noReason: "—",
    status: {
      QUEUED: "Queued",
      PROCESSING: "Processing",
      READY: "Package created",
      DUPLICATE: "Duplicate",
      NEEDS_REVIEW: "Needs review",
      FAILED: "Failed",
      CANCELLED: "Cancelled",
    },
    reason: {
      ARCHIVE_CORRUPT: "The archive is corrupt.",
      ARCHIVE_TOO_LARGE: "The archive is too large.",
      EMPTY_ARCHIVE: "The archive has no files.",
      PATH_TRAVERSAL: "The archive has an unsafe file path.",
      SYMLINK: "The archive contains a symbolic link.",
      NESTED_ARCHIVE: "Archives inside archives are not supported.",
      TOO_MANY_FILES: "The archive has too many files.",
      TOTAL_TOO_LARGE: "The unpacked archive is too large.",
      ENTRY_TOO_LARGE: "A file in the archive is too large.",
      COMPRESSION_RATIO: "The archive is suspiciously compressed.",
      TIME_BUDGET: "Unpacking the archive took too long.",
      DUPLICATE_NAME: "The archive has files with the same name.",
      ENCRYPTED_ENTRY: "A file in the archive is password-protected.",
      DUPLICATE_INVOICE: "This invoice is already in a package — no new package was created.",
      NOT_AN_INVOICE: "The file was not recognised as an invoice — review it manually.",
      PROCESSING_ERROR: "A processing error occurred. You can try again.",
    },
  },
});
