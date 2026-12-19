import { defineTexts } from "@payproof/api-client/i18n";

/** Import center (W-40): the list of batches. */
export const listText = defineTexts({
  az: {
    title: "Kütləvi idxal",
    description:
      "Yüklənmiş idxallar və vəziyyəti. İdxal yalnız paket yaradır — təsdiq və ixrac ayrıca, insan tərəfindən edilir.",
    caption: "İdxallar",
    emptyTitle: "Hələ idxal yoxdur",
    emptyDescription: "Kütləvi yüklənmiş fayllar burada görünəcək.",
    col: { created: "Yaradılıb", state: "Vəziyyət", files: "Fayllar", open: "Aç" },
    state: { PROCESSING: "Emal olunur", COMPLETED: "Tamamlandı" },
    files: (done: number, total: number, problems: number) =>
      `${done} / ${total} işlənib${problems ? ` · ${problems} problem` : ""}`,
    open: "İdxala bax",
  },
  en: {
    title: "Bulk import",
    description:
      "Uploaded imports and their state. Import only creates packages — approval and export are done separately, by a person.",
    caption: "Imports",
    emptyTitle: "No imports yet",
    emptyDescription: "Files uploaded in bulk will appear here.",
    col: { created: "Created", state: "State", files: "Files", open: "Open" },
    state: { PROCESSING: "Processing", COMPLETED: "Completed" },
    files: (done, total, problems) =>
      `${done} / ${total} processed${problems ? ` · ${problems} with problems` : ""}`,
    open: "View import",
  },
});
