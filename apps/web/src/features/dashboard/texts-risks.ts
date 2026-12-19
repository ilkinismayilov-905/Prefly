import { defineTexts } from "@payproof/api-client/i18n";

/** Operations dashboard (W-41a), auditor view: risk flags that carry their own evidence. */
export const risksText = defineTexts({
  az: {
    title: "Əsaslandırılmış risk işarələri",
    note: "Hər işarə mənbə siyahısına keçid verir; sübutu olmayan işarə göstərilmir.",
    ruleRisk: (rule: string, fail: number, unknown: number) =>
      `${rule}: ${fail} uyğunsuz, ${unknown} naməlum`,
    invalidApproval: (invoice: string, version: number) =>
      `${invoice} · v${version} təsdiqi etibarsızlaşıb`,
    none: "Risk işarəsi yoxdur.",
  },
  en: {
    title: "Evidence-based risk flags",
    note: "Each flag links to its source list; a flag without evidence is not shown.",
    ruleRisk: (rule, fail, unknown) => `${rule}: ${fail} mismatched, ${unknown} unknown`,
    invalidApproval: (invoice, version) => `${invoice} · v${version} approval invalidated`,
    none: "No risk flags.",
  },
});
