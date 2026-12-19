import { defineTexts } from "@payproof/api-client/i18n";

/** Operations dashboard (W-41a/b): blocked value kept apart from the evidence-backed mismatch. */
export const blockedText = defineTexts({
  az: {
    title: "Bloklanmış paketlər",
    caption: "Bloklanmış paketlərin tam faktura dəyəri — valyuta üzrə",
    mismatch: "Ölçülə bilən uyğunsuzluq",
    formulaTitle: "Məbləğ necə hesablanır",
    formulaValue:
      "Faktura dəyəri — düzəliş və ya yoxlama gözləyən paketlərin tam faktura cəmidir; itki deyil.",
    formulaMismatch:
      "Ölçülə bilən uyğunsuzluq — yalnız sübutlu R-005 fərqidir (mütləq qiymət). Sübutu olmayan fərq məbləğə daxil edilmir.",
    formulaCurrency: "Hər iki məbləğ valyuta üzrə ayrıca göstərilir; AZN və USD toplanmır.",
    count: (n: number) => `${n} bloklanmış paket`,
    countLink: (n: number) => `${n} bloklanmış paketə bax`,
    noMismatch: "Sübutlu fərq yoxdur",
    notMeasured: "Sübutlu fərq ölçülməyib",
    dataGap: (n: number) => `${n} paket üçün sübutlu fərq ölçülə bilmir — məlumat çatışmazlığı.`,
    empty: "Bloklanmış paket yoxdur.",
  },
  en: {
    title: "Blocked packages",
    caption: "Full invoice value of blocked packages — per currency",
    mismatch: "Measurable mismatch",
    formulaTitle: "How the amount is computed",
    formulaValue:
      "Invoice value is the full invoice total of the packages awaiting a fix or review; it is not a loss.",
    formulaMismatch:
      "Measurable mismatch is only the evidence-backed R-005 difference (absolute value). A difference without evidence is not included.",
    formulaCurrency: "Both amounts are shown per currency; AZN and USD are never added.",
    count: (n) => `${n} blocked package${n === 1 ? "" : "s"}`,
    countLink: (n) => `View ${n} blocked package${n === 1 ? "" : "s"}`,
    noMismatch: "No evidence-backed difference",
    notMeasured: "The evidence-backed difference is not measured",
    dataGap: (n) =>
      `For ${n} package${n === 1 ? "" : "s"} the evidence-backed difference cannot be measured — data gap.`,
    empty: "No blocked packages.",
  },
});
