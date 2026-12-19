import { defineTexts } from "@payproof/api-client/i18n";

/** Operations dashboard (W-41a): blocked value kept apart from the evidence-backed mismatch. */
export const blockedText = defineTexts({
  az: {
    title: "Bloklanmış paketlər",
    caption: "Bloklanmış paketlərin tam faktura dəyəri — valyuta üzrə",
    mismatch: "Ölçülə bilən uyğunsuzluq",
    note: "Faktura dəyəri itki deyil. Uyğunsuzluq yalnız sübutlu R-005 fərqidir; sübutu olmayan fərq məbləğə daxil edilmir.",
    count: (n: number) => `${n} bloklanmış paket`,
    noMismatch: "Sübutlu fərq yoxdur",
    dataGap: (n: number) => `${n} paket üçün sübutlu fərq ölçülə bilmir — məlumat çatışmazlığı.`,
    empty: "Bloklanmış paket yoxdur.",
  },
  en: {
    title: "Blocked packages",
    caption: "Full invoice value of blocked packages — per currency",
    mismatch: "Measurable mismatch",
    note: "The invoice value is not a loss. The mismatch is only the evidence-backed R-005 difference; a difference without evidence is not included.",
    count: (n) => `${n} blocked package${n === 1 ? "" : "s"}`,
    noMismatch: "No evidence-backed difference",
    dataGap: (n) =>
      `For ${n} package${n === 1 ? "" : "s"} the evidence-backed difference cannot be measured — data gap.`,
    empty: "No blocked packages.",
  },
});
