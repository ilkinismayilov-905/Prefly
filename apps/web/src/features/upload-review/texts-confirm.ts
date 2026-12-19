import { defineTexts } from "@payproof/api-client/i18n";

/** Smart Upload (W-39): confirming one group. */
export const confirmText = defineTexts({
  az: {
    confirm: "Qrupu təsdiqlə və paketi yarat",
    sending: "Göndərilir…",
    lacking: (items: string) => `Paketi yaratmaq üçün çatışmır: ${items}.`,
    created: "Paket yaradıldı, sənədlər emal olunur.",
    already: "Bu faktura artıq başqa seçimlə təsdiqlənib. Mövcud paketi açın.",
    open: "Paketi aç",
    failed: "Paket yaradılmadı.",
  },
  en: {
    confirm: "Confirm the group and create the package",
    sending: "Sending…",
    lacking: (items) => `Missing to create the package: ${items}.`,
    created: "Package created, documents are being processed.",
    already: "This invoice was already confirmed with another choice. Open the existing package.",
    open: "Open package",
    failed: "The package was not created.",
  },
});
