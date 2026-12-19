import { defineTexts } from "../dict";

/** Overview: role summaries and metrics, every figure a link to the registry (W-41a/b). */
export const insightText = defineTexts({
  az: {
    label: "Rola görə xülasə",
    open: "Reyestrdə aç",
    scope: {
      owner: "Məsul",
      ownerAll: "Bütün istifadəçilər",
      from: "Tarixdən",
      to: "Tarixədək",
      hint: "Faktura tarixi. Say, məbləğ və reyestr eyni filtrlə hesablanır.",
    },
    metrics: {
      title: "Göstəricilər",
      missing: "Bu rejimdə ətraflı göstəricilər hesablanmır.",
      totals: "Faktura məbləği (valyuta üzrə)",
      totalsLabel: "Faktura məbləği",
      packages: (n: number) => `${n} paket`,
      blockedTitle: "Bloklanmış paketlər",
      blockedValue: "Tam faktura dəyəri",
      mismatch: "Ölçülə bilən uyğunsuzluq",
      mismatchNone: "Sübutla ölçülən fərq yoxdur.",
      gap: (n: number) =>
        `Məlumat çatışmazlığı: ${n} paketdə fərq sübutla hesablanmayıb — onlar "ölçülməyib" sayılır, qənaət kimi göstərilmir.`,
      timings: "Müddətlər",
      processing: "Emal (yaradılma → ilk təsdiq)",
      firstResolution: "İlk həll",
      lastResolution: "Son həll",
      samples: (n: number) => `${n} nümunə`,
      hours: (v: string) => `${v.replace(".", ",")} saat`,
      overdue: "Gecikmiş tapşırıqlar",
      overdueValue: (tasks: number, packages: number) => `${tasks} tapşırıq · ${packages} paket`,
      customers: "Problemli müştərilər",
      customerRow: (blocked: number, overdue: number) =>
        `${blocked} bloklanmış paket · ${overdue} gecikmiş tapşırıq`,
      noData: "Bu dövr üçün məlumat yoxdur.",
      how: "Necə hesablanır?",
      howTotals:
        "Seçilmiş filtrlərdəki hər paketin çıxarılmış faktura cəmi, valyuta üzrə ayrıca toplanır. AZN və USD heç vaxt birləşdirilmir.",
      howBlocked:
        "Düzəliş və ya yoxlama gözləyən paketlərin tam faktura dəyəri. Ölçülə bilən uyğunsuzluq isə yalnız sübutlu pul qaydasının (R-005) mütləq fərqidir.",
      howTimings:
        "Orta müddət saatla, yalnız tamamlanmış nümunələr üzrə. Nümunə yoxdursa dəyər göstərilmir, sıfır yazılmır.",
      howOverdue: "Son tarixi bu gündən əvvəl olan və həll edilməmiş tapşırıqlar.",
    },
  },
  en: {
    label: "Role summary",
    open: "Open in registry",
    scope: {
      owner: "Owner",
      ownerAll: "All users",
      from: "From",
      to: "To",
      hint: "Invoice date. Counts, amounts and the registry use the same filter.",
    },
    metrics: {
      title: "Metrics",
      missing: "Detailed metrics are not computed in this mode.",
      totals: "Invoice amount (per currency)",
      totalsLabel: "Invoice amount",
      packages: (n: number) => `${n} packages`,
      blockedTitle: "Blocked packages",
      blockedValue: "Full invoice value",
      mismatch: "Measurable mismatch",
      mismatchNone: "No evidence-backed difference.",
      gap: (n: number) =>
        `Data gap: the difference of ${n} packages is not backed by evidence — they count as "unmeasured", never as a saving.`,
      timings: "Durations",
      processing: "Processing (created → first approval)",
      firstResolution: "First resolution",
      lastResolution: "Last resolution",
      samples: (n: number) => `${n} samples`,
      hours: (v: string) => `${v} h`,
      overdue: "Overdue tasks",
      overdueValue: (tasks: number, packages: number) => `${tasks} tasks · ${packages} packages`,
      customers: "Problem customers",
      customerRow: (blocked: number, overdue: number) =>
        `${blocked} blocked packages · ${overdue} overdue tasks`,
      noData: "No data for this period.",
      how: "How is this calculated?",
      howTotals:
        "The extracted invoice total of every package in the selected filters, summed per currency. AZN and USD are never combined.",
      howBlocked:
        "The full invoice value of packages waiting for a fix or a review. The measurable mismatch is only the absolute difference of an evidence-backed money rule (R-005).",
      howTimings:
        "Average duration in hours over completed samples only. Without samples no value is shown, never zero.",
      howOverdue: "Unresolved tasks whose due date is before today.",
    },
  },
});
