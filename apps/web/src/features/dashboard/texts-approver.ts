import { defineTexts } from "@payproof/api-client/i18n";

/** Operations dashboard (W-41a), approver view: approval queue, per-currency totals, timing. */
export const approverText = defineTexts({
  az: {
    queueTitle: "İlkin təsdiq növbəsi",
    queueLink: (n: number) => `Təsdiq gözləyən paketlərə bax (${n})`,
    queueEmpty: "Təsdiq gözləyən paket yoxdur.",
    totalsCaption: "Təsdiq növbəsi — valyuta üzrə faktura cəmi",
    currency: "Valyuta",
    packages: "Paket",
    amount: "Faktura cəmi",
    timeTitle: "Orta emal müddəti",
    timeValue: (hours: string) => `${hours.replace(".", ",")} saat`,
    timeSample: (n: number) => `paketin yaradılmasından ilk təsdiqə qədər, ${n} paket üzrə`,
    timeNone: "Hələ ilk təsdiqi olan paket yoxdur — müddət ölçülməyib.",
    noMetrics: "Göstəricilər hələ yüklənməyib.",
  },
  en: {
    queueTitle: "Initial approval queue",
    queueLink: (n) => `View packages awaiting approval (${n})`,
    queueEmpty: "No packages awaiting approval.",
    totalsCaption: "Approval queue — invoice total per currency",
    currency: "Currency",
    packages: "Packages",
    amount: "Invoice total",
    timeTitle: "Average processing time",
    timeValue: (hours) => `${hours} hours`,
    timeSample: (n) =>
      `from package creation to first approval, over ${n} package${n === 1 ? "" : "s"}`,
    timeNone: "No package has a first approval yet — the time is not measured.",
    noMetrics: "Metrics are not loaded yet.",
  },
});
