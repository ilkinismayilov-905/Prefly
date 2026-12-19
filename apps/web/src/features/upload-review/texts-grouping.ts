import { defineTexts } from "@payproof/api-client/i18n";

/** Smart Upload (W-39): the grouping view. */
export const groupingText = defineTexts({
  az: {
    title: "Təklif olunan paketlər",
    separate: "Hər faktura ayrı paketdir. Bir neçə faktura səssizcə birləşdirilmir.",
    none: "Faktura tapılmadı. Fayl növünü əl ilə “Faktura” seçin.",
    group: (name: string) => `Faktura: ${name}`,
    facts: (no: string | null, po: string | null, date: string | null) =>
      [no && `№ ${no}`, po && `PO ${po}`, date].filter(Boolean).join(" · "),
    linked: "Bağlı fayllar",
    link: { PO_NUMBER: "eyni PO nömrəsi", AI_SUGGESTION: "süni intellekt təklifi" },
    customer: (name: string) => `Təklif olunan müştəri: ${name}`,
    candidates: (names: string) => `Bir neçə müştəri uyğun gəlir (${names}). Özünüz seçin.`,
    noCustomer: "Müştəri təklif olunmayıb. Özünüz seçin.",
    created: "Paket yaradılıb.",
    unassigned: "Qrupa aid edilməyən fayllar",
    why: {
      NOT_CLASSIFIED: "hələ təsnif edilməyib",
      UNKNOWN_KIND: "növü naməlumdur",
      ATTACHMENT: "əlavə sənəddir, paketə daxil edilmir",
      NO_MATCH: "heç bir fakturaya uyğun gəlmədi",
      AMBIGUOUS: "bir neçə fakturaya uyğun gəlir, özünüz seçin",
    },
  },
  en: {
    title: "Proposed packages",
    separate: "Every invoice is its own package. Several invoices are never merged silently.",
    none: "No invoice found. Set a file's kind to “Invoice” by hand.",
    group: (name) => `Invoice: ${name}`,
    facts: (no, po, date) =>
      [no && `No. ${no}`, po && `PO ${po}`, date].filter(Boolean).join(" · "),
    linked: "Linked files",
    link: { PO_NUMBER: "same PO number", AI_SUGGESTION: "AI suggestion" },
    customer: (name) => `Proposed customer: ${name}`,
    candidates: (names) => `Several customers match (${names}). Choose yourself.`,
    noCustomer: "No customer proposed. Choose yourself.",
    created: "Package created.",
    unassigned: "Files outside any group",
    why: {
      NOT_CLASSIFIED: "not classified yet",
      UNKNOWN_KIND: "kind unknown",
      ATTACHMENT: "an attachment, not part of a package",
      NO_MATCH: "matches no invoice",
      AMBIGUOUS: "matches several invoices, choose yourself",
    },
  },
});
