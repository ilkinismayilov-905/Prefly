import { defineTexts } from "@payproof/api-client/i18n";

/** Operations dashboard (W-41a), auditor view: read-only, only what the audit log gives. */
export const auditorText = defineTexts({
  az: {
    scope: (n: number) => `Son ${n} audit hadisəsi üzrə. Tam jurnal üçün audit tarixçəsinə keçin.`,
    latest: "Son dəyişikliklər",
    corrections: "Əl düzəlişləri",
    duplicates: "Dublikatlar",
    rules: "Qayda və tələb dəyişiklikləri",
    rulesNote:
      "Kontraktda qayda versiyası nömrəsi yoxdur — yalnız dəyişiklik hadisələri göstərilir.",
    none: "Bu dövrdə hadisə yoxdur.",
    openAudit: "Hamısına audit tarixçəsində bax",
    system: "Sistem",
  },
  en: {
    scope: (n) => `Based on the latest ${n} audit events. Open the audit history for the full log.`,
    latest: "Latest changes",
    corrections: "Manual corrections",
    duplicates: "Duplicates",
    rules: "Rule and requirement changes",
    rulesNote: "The contract has no rule version number — only the change events are shown.",
    none: "No events in this period.",
    openAudit: "See all in the audit history",
    system: "System",
  },
});
