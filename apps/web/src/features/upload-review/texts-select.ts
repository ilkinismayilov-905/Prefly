import type { Schemas } from "@payproof/api-client";
import { defineTexts } from "@payproof/api-client/i18n";

type Reason = Schemas["UploadScanReason"];

/** Smart Upload (W-39): choosing files and their scan result. */
export const selectText = defineTexts({
  az: {
    dropTitle: "Faylları bura atın və ya seçin",
    dropHint: "PDF, şəkil, XLSX və ya CSV. Bir sorğuda ən çox 20 fayl, hər biri 20 MB-dək.",
    choose: "Faylları seç",
    checking: "Fayllar yoxlanılır…",
    checked: (n: number, bad: number) =>
      bad ? `${n} fayl yoxlandı, ${bad} fayl qəbul edilmədi.` : `${n} fayl yoxlandı.`,
    listTitle: "Yüklənmiş fayllar",
    empty: "Hələ fayl seçilməyib.",
    remove: (name: string) => `${name} faylını sil`,
    notUsable: "Bu fayl qruplaşdırmaya daxil edilmir.",
    status: {
      CLEAN: "Təmiz",
      QUARANTINED: "Karantində",
      REJECTED: "Rədd edildi",
      PENDING_SCAN: "Yoxlanılır",
    } satisfies Record<Schemas["UploadScanStatus"], string>,
    reason: {
      CORRUPT: "Fayl zədələnib.",
      ENCRYPTED: "Fayl parolla qorunur.",
      ACTIVE_CONTENT: "Fayl aktiv məzmun (makro, skript) daşıyır.",
      EMBEDDED_FILE: "Faylın içində başqa fayl var.",
      EXECUTABLE: "İcra olunan fayldır.",
      COMPRESSION_BOMB: "Fayl şübhəli dərəcədə sıxılıb.",
      EMPTY_FILE: "Fayl boşdur.",
      FILE_TOO_LARGE: "Fayl 20 MB-dan böyükdür.",
      TOO_MANY_PAGES: "Faylda 50 səhifədən çox var.",
      UNSUPPORTED_TYPE: "Bu fayl növü dəstəklənmir.",
      ARCHIVE_NOT_SUPPORTED: "Arxiv faylları dəstəklənmir.",
      EXTENSION_MISMATCH: "Uzantı faylın məzmununa uyğun gəlmir.",
      MIME_MISMATCH: "Faylın növü bəyan olunanla üst-üstə düşmür.",
    } satisfies Record<Reason, string>,
  },
  en: {
    dropTitle: "Drop files here or choose them",
    dropHint: "PDF, image, XLSX or CSV. Up to 20 files per request, 20 MB each.",
    choose: "Choose files",
    checking: "Checking files…",
    checked: (n, bad) => (bad ? `${n} files checked, ${bad} not accepted.` : `${n} files checked.`),
    listTitle: "Uploaded files",
    empty: "No files chosen yet.",
    remove: (name) => `Remove ${name}`,
    notUsable: "This file is not part of the grouping.",
    status: {
      CLEAN: "Clean",
      QUARANTINED: "Quarantined",
      REJECTED: "Rejected",
      PENDING_SCAN: "Scanning",
    },
    reason: {
      CORRUPT: "The file is corrupt.",
      ENCRYPTED: "The file is password-protected.",
      ACTIVE_CONTENT: "The file carries active content (macro, script).",
      EMBEDDED_FILE: "The file contains another file.",
      EXECUTABLE: "The file is executable.",
      COMPRESSION_BOMB: "The file is suspiciously compressed.",
      EMPTY_FILE: "The file is empty.",
      FILE_TOO_LARGE: "The file is larger than 20 MB.",
      TOO_MANY_PAGES: "The file has more than 50 pages.",
      UNSUPPORTED_TYPE: "This file type is not supported.",
      ARCHIVE_NOT_SUPPORTED: "Archives are not supported.",
      EXTENSION_MISMATCH: "The extension does not match the content.",
      MIME_MISMATCH: "The type does not match the declared one.",
    },
  },
});
