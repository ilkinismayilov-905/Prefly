import { defineTexts } from "@payproof/api-client/i18n";

/** Import center (W-40): recovery actions on a batch. */
export const actionsText = defineTexts({
  az: {
    label: "İdxal əməliyyatları",
    retry: "Uğursuzları yenidən emal et",
    retried: "Uğursuz fayllar yenidən növbəyə alındı.",
    nothingToRetry: "Yenidən cəhd oluna bilən fayl yoxdur.",
    cancel: "Başlamayanları ləğv et",
    cancelTitle: "Başlamayan fayllar ləğv edilsin?",
    cancelDescription:
      "Növbədə gözləyən fayllar ləğv ediləcək və paket yaradılmayacaq. Artıq emal olunanlara toxunulmur.",
    cancelConfirm: "Bəli, ləğv et",
    cancelled: "Növbədəki fayllar ləğv edildi.",
    csv: "Xəta hesabatı (CSV)",
    csvDone: "Xəta hesabatı CSV kimi yükləndi.",
  },
  en: {
    label: "Import actions",
    retry: "Retry failed files",
    retried: "Failed files were queued again.",
    nothingToRetry: "No file can be retried.",
    cancel: "Cancel files not started",
    cancelTitle: "Cancel the files that have not started?",
    cancelDescription:
      "Queued files will be cancelled and no package will be created for them. Files already processed are not touched.",
    cancelConfirm: "Yes, cancel",
    cancelled: "Queued files were cancelled.",
    csv: "Error report (CSV)",
    csvDone: "Error report downloaded as CSV.",
  },
});
