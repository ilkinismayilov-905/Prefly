import { defineTexts } from "@payproof/api-client/i18n";

/** Overview filter bar (W-41b): period, customer and owner move every figure of the page together. */
export const filterText = defineTexts({
  az: {
    label: "Dövr, müştəri və məsul şəxs",
    hint: "Seçim bütün sayları, valyuta cəmlərini və reyestrə keçidləri birlikdə dəyişir. Tarix faktura tarixinə görədir.",
    emptyTitle: "Seçilmiş dövrdə paket yoxdur",
    emptyDescription: "Bu filtrlərə uyğun paket tapılmadı — göstərici və ya trend göstərilmir.",
  },
  en: {
    label: "Period, customer and owner",
    hint: "The selection changes every count, currency total and registry link together. The dates refer to the invoice date.",
    emptyTitle: "No packages in the selected period",
    emptyDescription: "No package matches these filters — no figure or trend is shown.",
  },
});
