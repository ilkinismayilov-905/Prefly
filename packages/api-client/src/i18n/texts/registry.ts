import { defineTexts } from "../dict";

/** Customer registry (W-34): list, search and archive filter. Web-only; the prototype has no registry. */
export const registryText = defineTexts({
  az: {
    title: "Müştərilər",
    description:
      "Müştəri profilləri, əlaqə və ödəniş müddəti. Arxivlənmiş müştərinin paketləri və tarixçəsi saxlanılır.",
    searchLabel: "Müştəri axtar",
    searchPlaceholder: "Ad, VÖEN və ya xarici ID",
    showArchived: "Arxivlənmişləri göstər",
    add: "Müştəri əlavə et",
    columns: {
      name: "Müştəri",
      voen: "VÖEN",
      contact: "Əlaqə",
      term: "Müddət",
      rules: "Qayda dəsti",
    },
    paymentTerm: (days: number) => `${days} gün`,
    noContact: "Əlaqə yoxdur",
    noRules: "Qayda dəsti yoxdur",
    rulesVersion: (v: number) => `v${v}`,
    archived: "Arxivdə",
    open: (name: string) => `${name} profilini aç`,
    count: (n: number) => `${n} müştəri`,
    emptyTitle: "Müştəri tapılmadı",
    emptyBody: "Axtarışı dəyişin və ya yeni müştəri əlavə edin.",
    noPermission: "Müştəri əlavə etmək üçün səlahiyyət lazımdır.",
  },
  en: {
    title: "Customers",
    description:
      "Customer profiles, contact and payment term. An archived customer keeps its packages and history.",
    searchLabel: "Search customers",
    searchPlaceholder: "Name, VÖEN or external ID",
    showArchived: "Show archived",
    add: "Add customer",
    columns: {
      name: "Customer",
      voen: "VÖEN",
      contact: "Contact",
      term: "Term",
      rules: "Rule set",
    },
    paymentTerm: (days) => `${days} days`,
    noContact: "No contact",
    noRules: "No rule set",
    rulesVersion: (v) => `v${v}`,
    archived: "Archived",
    open: (name) => `Open ${name} profile`,
    count: (n) => `${n} customers`,
    emptyTitle: "No customer found",
    emptyBody: "Change the search or add a new customer.",
    noPermission: "You need permission to add a customer.",
  },
});
