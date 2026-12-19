import { defineTexts } from "@payproof/api-client/i18n";

/** Import center (W-40): the batch page. */
export const screenText = defineTexts({
  az: {
    title: "İdxal",
    description: "Kütləvi yüklənmiş fayllar və hər birinin nəticəsi.",
    allImports: "Bütün idxallar",
    notFoundTitle: "İdxal tapılmadı",
    notFoundBody: "Bu idxal mövcud deyil, başqa şirkətə aiddir və ya müddəti bitib.",
    live: {
      running: (open: number) => `İdxal davam edir: ${open} fayl hələ işlənməyib.`,
      settled: "İdxal tamamlandı. Nəticələr aşağıdadır.",
    },
  },
  en: {
    title: "Import",
    description: "Files uploaded in bulk and the outcome of each.",
    allImports: "All imports",
    notFoundTitle: "Import not found",
    notFoundBody: "This import does not exist, belongs to another company or has expired.",
    live: {
      running: (open) => `Import in progress: ${open} files not processed yet.`,
      settled: "Import finished. The results are below.",
    },
  },
});
