import { defineTexts } from "@payproof/api-client/i18n";

/** Smart Upload (W-39): what a group needs to be created vs. to be approved. */
export const requirementsText = defineTexts({
  az: {
    create: "Yaratmaq üçün məcburi",
    approval: "Təsdiq üçün tələb olunur",
    item: {
      customer: "Müştəri",
      invoice: "Faktura",
      owner: "Məsul şəxs",
      ORDER: "Sifariş",
      DELIVERY_NOTE: "Təhvil sənədi",
    },
    done: "var",
    absent: "yoxdur",
    approvalMissing: "Paket yaranacaq, amma çatışan sənəd olmadan təsdiq bloklanacaq.",
    approvalUnknown:
      "Təsdiq tələbləri müştəri qaydasından asılıdır və seçilmiş müştəri üçün hələ bəlli deyil. Sifariş və təhvil sənədi indi istəyə bağlıdır.",
    approvalNone: "Müştəri qaydasına görə sifariş və təhvil sənədi tələb olunmur.",
  },
  en: {
    create: "Required to create",
    approval: "Required for approval",
    item: {
      customer: "Customer",
      invoice: "Invoice",
      owner: "Responsible",
      ORDER: "Order",
      DELIVERY_NOTE: "Delivery note",
    },
    done: "present",
    absent: "missing",
    approvalMissing:
      "The package will be created, but approval stays blocked without the missing document.",
    approvalUnknown:
      "Approval needs depend on the customer rule and are not known yet for the chosen customer. Order and delivery note are optional for now.",
    approvalNone: "The customer rule requires neither an order nor a delivery note.",
  },
});
