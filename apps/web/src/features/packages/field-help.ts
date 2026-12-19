import { defineTexts } from "@payproof/api-client/i18n";

/** One-line explanations under the three file fields of the simple form. */
export const fieldHelp = defineTexts({
  az: {
    invoice:
      "Faktura satıcının göndərdiyi ödəniş sənədidir: nömrə, tarix, tərəflər və məbləğ burada olur.",
    order:
      "Sifariş alıcının mal və ya xidmət üçün verdiyi sənəddir (PO). Fakturadakı PO nömrəsi ilə tutuşdurulur. İndi istəyə bağlıdır, amma müştəri qaydası tələb edirsə təsdiq bloklanır.",
    delivery:
      "Təhvil sənədi mal və ya xidmətin təhvil verildiyini təsdiq edən akt və ya qaimədir. İndi istəyə bağlıdır, amma müştəri qaydası tələb edirsə təsdiq bloklanır.",
  },
  en: {
    invoice:
      "The invoice is the payment document the seller sent: number, date, parties and amount.",
    order:
      "The order is what the buyer placed for goods or services (PO). It is matched with the PO number on the invoice. Optional for now, but approval is blocked if the customer rule requires it.",
    delivery:
      "The delivery note confirms that the goods or services were handed over. Optional for now, but approval is blocked if the customer rule requires it.",
  },
});
