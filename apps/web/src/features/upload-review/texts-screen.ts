import { defineTexts } from "@payproof/api-client/i18n";

/** Smart Upload (W-39): the screen. */
export const screenText = defineTexts({
  az: {
    title: "Çoxfayllı yükləmə",
    description:
      "Faktura, sifariş və təhvil sənədlərini birlikdə yükləyin. Sistem növü və müştərini təklif edir, qrupu siz təsdiqləyirsiniz.",
    noAccess: "Bu əməliyyat üçün icazəniz yoxdur.",
    expired: "Yükləmə sessiyasının vaxtı bitib. Faylları yenidən seçin.",
  },
  en: {
    title: "Multi-file upload",
    description:
      "Upload the invoice, order and delivery note together. The system proposes kinds and customers; you confirm each group.",
    noAccess: "You do not have permission for this action.",
    expired: "The upload session has expired. Choose the files again.",
  },
});
