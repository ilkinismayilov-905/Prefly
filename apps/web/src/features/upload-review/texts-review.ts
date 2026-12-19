import type { Schemas } from "@payproof/api-client";
import { defineTexts } from "@payproof/api-client/i18n";

/** Smart Upload (W-39): recognised kinds, proposals and grouping. */
export const reviewText = defineTexts({
  az: {
    kind: {
      INVOICE: "Faktura",
      ORDER: "Sifariş",
      DELIVERY_NOTE: "Təhvil sənədi",
      ATTACHMENT: "Əlavə sənəd",
      UNKNOWN: "Naməlum",
    } satisfies Record<Schemas["UploadDocumentKind"], string>,
    kindField: (name: string) => `Sənəd növü: ${name}`,
    choose: "Növü seçin…",
    source: (s: "FILE_NAME" | "TEXT" | "MANUAL") =>
      `Tanındı: ${{ FILE_NAME: "fayl adından", TEXT: "mətndən", MANUAL: "əl ilə seçildi" }[s]}.`,
    suggested: (k: string) => `Süni intellekt təklifi: ${k}. Təsdiqlənməyib — özünüz seçin.`,
    unknown: "Növ tanınmadı. Naməlum fayl avtomatik qəbul edilmir, növü özünüz seçin.",
    inPackage: "Fayl artıq paketə əlavə olunub.",
    preview: (name: string) => `${name} önbaxışı`,
    noPreview: "Bu fayl üçün önbaxış göstərilmir.",
  },
  en: {
    kind: {
      INVOICE: "Invoice",
      ORDER: "Order",
      DELIVERY_NOTE: "Delivery note",
      ATTACHMENT: "Attachment",
      UNKNOWN: "Unknown",
    },
    kindField: (name) => `Document kind: ${name}`,
    choose: "Choose a kind…",
    source: (s) =>
      `Recognised ${{ FILE_NAME: "from the file name", TEXT: "from the text", MANUAL: "by hand" }[s]}.`,
    suggested: (k) => `AI suggestion: ${k}. Not confirmed — choose yourself.`,
    unknown: "Kind not recognised. An unknown file is never accepted automatically; choose it.",
    inPackage: "The file is already in a package.",
    preview: (name) => `Preview of ${name}`,
    noPreview: "No preview is shown for this file.",
  },
});
