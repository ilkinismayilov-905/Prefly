import { customersText as t } from "@payproof/api-client/i18n";
import { FileText, Hash, PenLine, Truck } from "lucide-react";
import { RequirementRow } from "./requirement-row";

export type Flag = "require_po" | "require_delivery" | "require_signature";

/**
 * The documents a customer requires, each with the checks it drives. The invoice is always there;
 * the signature sits under the delivery document it is read from.
 */
export function DocumentRequirements({
  flags,
  onChange,
}: {
  flags: Record<Flag, boolean>;
  /** Returns undefined for a read-only row. */
  onChange: (flag: Flag) => ((checked: boolean) => void) | undefined;
}) {
  return (
    <div className="divide-border flex flex-col divide-y">
      <RequirementRow
        icon={FileText}
        label={t.invoice}
        rules="R-003 · R-005 · R-006 · R-009"
        hint={t.invoiceAlways}
        checked
      />
      <RequirementRow
        icon={Hash}
        label={t.requirePo}
        rules="R-001"
        hint={t.poHint}
        checked={flags.require_po}
        onChange={onChange("require_po")}
      />
      <RequirementRow
        icon={Truck}
        label={t.requireDelivery}
        rules="R-007"
        hint={t.deliveryHint}
        checked={flags.require_delivery}
        onChange={onChange("require_delivery")}
      />
      <RequirementRow
        nested
        icon={PenLine}
        label={t.requireSignature}
        rules="R-008"
        hint={t.signatureHint}
        note={
          flags.require_signature && !flags.require_delivery ? t.signatureNeedsDelivery : undefined
        }
        checked={flags.require_signature}
        onChange={onChange("require_signature")}
      />
    </div>
  );
}
