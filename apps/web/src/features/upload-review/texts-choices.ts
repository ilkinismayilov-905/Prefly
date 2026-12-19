import { defineTexts } from "@payproof/api-client/i18n";

/** Smart Upload (W-39): the choices of one group. */
export const choicesText = defineTexts({
  az: {
    customer: "Müştəri",
    owner: "Məsul şəxs",
    order: "Sifariş faylı (istəyə bağlı)",
    delivery: "Təhvil sənədi faylı (istəyə bağlı)",
    choose: "Seçin…",
    none: "Seçilməyib",
  },
  en: {
    customer: "Customer",
    owner: "Responsible",
    order: "Order file (optional)",
    delivery: "Delivery note file (optional)",
    choose: "Choose…",
    none: "None",
  },
});
