import { defineTexts } from "@payproof/api-client/i18n";

/** Operations dashboard (W-41a), operator view: links into the registries, no invented numbers. */
export const operatorText = defineTexts({
  az: {
    title: "Mənim işim",
    mine: "Mənə aid paketlər",
    mineHint: "Məsul şəxsi mən olduğum bütün paketlər.",
    fix: "Düzəliş gözləyən paketlər",
    fixHint: "Mənə aid, düzəliş tələb edən paketlər — ən uzun gözləyən birinci.",
    recent: "Son yüklənmiş paketlər",
    recentHint: "Mənə aid, emal olunan və ya yoxlama gözləyən paketlər.",
    overdue: "Gecikmiş tapşırıqlar",
    overdueHint: "Müddəti keçmiş açıq tapşırıqlar — mənə təyin olunanlar siyahıda.",
    overdueCount: (tasks: number, packages: number) =>
      `Şirkətdə ${tasks} gecikmiş tapşırıq, ${packages} paket`,
    overdueNone: "Gecikmiş tapşırıq yoxdur.",
  },
  en: {
    title: "My work",
    mine: "My packages",
    mineHint: "Every package I am responsible for.",
    fix: "Packages awaiting a fix",
    fixHint: "My packages that need a fix — longest waiting first.",
    recent: "Recently uploaded packages",
    recentHint: "My packages that are processing or awaiting review.",
    overdue: "Overdue tasks",
    overdueHint: "Open tasks past their due date — the ones assigned to me are listed.",
    overdueCount: (tasks, packages) =>
      `${tasks} overdue task${tasks === 1 ? "" : "s"} in the company, ${packages} package${packages === 1 ? "" : "s"}`,
    overdueNone: "No overdue tasks.",
  },
});
