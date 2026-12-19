"use client";

import type { Schemas } from "@payproof/api-client";
import { formatDate } from "@payproof/api-client/format";
import { decisionText as t } from "@payproof/api-client/i18n";
import { Undo2 } from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Banner } from "@/components/ui/layout";
import { useDecisions, useResubmit } from "../decisions";

/**
 * Shows the operator why the approver returned or rejected the package: reason, responsible
 * person, required work and due date, straight from the decision journal. A return stays open
 * until a person resubmits — rechecking never closes it.
 */
export function DecisionBanner({ pkg }: { pkg: Schemas["PackageDetail"] }) {
  const decisions = useDecisions(pkg.id);
  const resubmit = useResubmit(pkg.id);
  const last = decisions.data?.filter((d) => d.kind !== "APPROVE").at(-1);
  if (!last) return null;
  if (last.kind === "REJECT" && last.package_version === pkg.version)
    return (
      <Banner tone="danger" title={t.rejectedTitle(last.package_version)}>
        {last.reason && <p>{t.reasonLine(last.reason)}</p>}
        <p>{t.returnedBy(last.actor.full_name)}</p>
      </Banner>
    );
  if (last.kind !== "RETURN_FOR_REVISION") return null;
  return (
    <Banner
      tone="warning"
      title={t.returnedTitle(last.package_version)}
      icon={Undo2}
      actions={
        pkg.permissions.can_edit && (
          <Button
            variant="outline"
            aria-disabled={resubmit.isPending}
            onClick={() =>
              resubmit.isPending ||
              resubmit.mutate(
                { expected_version: pkg.version },
                { onSuccess: () => toast.success(t.resubmitted) },
              )
            }
          >
            {resubmit.isPending ? t.resubmitting : t.resubmit}
          </Button>
        )
      }
    >
      {last.reason && <p>{t.reasonLine(last.reason)}</p>}
      {last.required_work && <p>{t.returnedWork(last.required_work)}</p>}
      {last.responsible && last.due_date && (
        <p>{t.returnedWho(last.responsible.full_name, formatDate(last.due_date))}</p>
      )}
      <p>{t.returnedBy(last.actor.full_name)}</p>
    </Banner>
  );
}
