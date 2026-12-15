import type { Schemas } from "@payproof/api-client";
import { checksText as ct, taskStatusLabel } from "@payproof/api-client/i18n";
import { Link2, ListChecks, PenLine, Pencil, Plus, Upload, type LucideIcon } from "lucide-react";
import Link from "next/link";
import { Button } from "@/components/ui/button";
import { fieldForCheck } from "../correction";

type Pkg = Schemas["PackageDetail"];
type Check = Schemas["CheckResult"];
export type Fixable = NonNullable<Check["fix_hint"]>;

const FIX: Record<Fixable, { label: () => string; Icon: LucideIcon }> = {
  link_order: { label: () => ct.pickOrder, Icon: Link2 },
  review_signature: { label: () => ct.reviewSignature, Icon: PenLine },
  edit_field: { label: () => ct.editField, Icon: Pencil },
  upload_delivery: { label: () => ct.uploadDelivery, Icon: Upload },
  upload_invoice: { label: () => ct.uploadInvoice, Icon: Upload },
};

/**
 * The fix the server suggests and the rule's task. Every fix changes the package, so it is
 * offered only when `can_edit` allows it (role AND state); a role that may not act sees no
 * button at all — the server checks every request again.
 */
export function IssueActions({
  check,
  pkg,
  onFix,
  onTask,
}: {
  check: Check;
  pkg: Pkg;
  onFix: (fix: Fixable, check: Check) => void;
  /** Absent when the role may not manage tasks. */
  onTask?: (check: Check) => void;
}) {
  const hint = check.fix_hint;
  const canFix =
    pkg.permissions.can_edit && hint && (hint !== "edit_field" || fieldForCheck(pkg, check));
  const task = pkg.tasks.find((x) => x.rule_id === check.rule_id && x.status !== "RESOLVED");
  if (!canFix && !task && !onTask) return null;
  const fix = canFix ? FIX[hint] : null;
  return (
    <div className="flex flex-wrap items-center gap-1.5">
      {fix && (
        <Button size="sm" onClick={() => onFix(hint!, check)}>
          <fix.Icon aria-hidden />
          {fix.label()}
        </Button>
      )}
      {task ? (
        // an open task is information for everyone, not an action
        <Link
          href="/tasks"
          title={task.step}
          className="border-border text-text-2 hover:bg-surface-2 focus-visible:ring-ring inline-flex h-7 items-center gap-1.5 rounded-md border px-2 text-xs outline-none focus-visible:ring-2 pointer-coarse:min-h-11"
        >
          <ListChecks aria-hidden className="size-3.5" />
          {`${task.number} · ${task.assignee.full_name} · ${taskStatusLabel[task.status]}`}
        </Link>
      ) : (
        onTask && (
          <Button size="sm" variant="ghost" onClick={() => onTask(check)}>
            <Plus aria-hidden />
            {ct.createTask}
          </Button>
        )
      )}
    </div>
  );
}
