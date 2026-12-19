import type { Schemas } from "@payproof/api-client";
import { actionLabel, decisionText, detailText as t, reviewText } from "@payproof/api-client/i18n";
import {
  Ban,
  Check,
  Clock,
  Download,
  FileText,
  Lock,
  RefreshCw,
  Undo2,
  Upload,
  type LucideIcon,
} from "lucide-react";
import { Button } from "@/components/ui/button";

// Inert, not `disabled`: it stays focusable, so the reason (title → description) can be read.
export const Inert = ({
  icon: Icon,
  label,
  reason,
  primary = false,
  size = "lg",
  onClick,
}: {
  icon: LucideIcon;
  label: string;
  reason: string;
  primary?: boolean;
  size?: "lg" | "sm";
  /** Explains on click (e.g. a toast); the action itself never runs. */
  onClick?: () => void;
}) => (
  <Button
    variant={primary ? "default" : "outline"}
    size={size}
    aria-disabled="true"
    title={reason}
    onClick={(e) => {
      e.preventDefault();
      onClick?.();
    }}
    className="aria-disabled:cursor-not-allowed aria-disabled:opacity-60"
  >
    <Icon aria-hidden />
    {label}
  </Button>
);

/** What the header can do next; an absent callback means the role or state does not allow it. */
export interface ApprovalActions {
  onApprove?: () => void;
  /** Return for revision / reject: approver only, own dialogs (never one bulk action). */
  onReturn?: () => void;
  onReject?: () => void;
  onExport?: () => void;
  onReExport: () => void;
  onReport: () => void;
  /** A one-off download (manifest, report) is running. */
  pending: boolean;
}

/**
 * Header actions by status and role. What the role can never do is not shown at all; what the
 * role may do but the state does not allow yet stays visible and explains why (inert).
 */
export function PackageActions({
  status,
  recheck,
  onUpload,
  approval,
  role,
}: {
  status: Schemas["PackageStatus"];
  /** Re-run the rules on the current version; absent when the role or state may not edit. */
  recheck?: { onClick: () => void; pending: boolean };
  /** Absent: the role may not upload (the server checks it again). */
  onUpload?: () => void;
  approval: ApprovalActions;
  /** Role permissions (`/me`), independent of the package state. */
  role: { approve: boolean; export: boolean };
}) {
  const primary =
    status === "READY_FOR_APPROVAL" ? (
      approval.onApprove ? (
        // three separate decisions; each states its own outcome in its dialog
        <>
          {approval.onReturn && (
            <Button variant="outline" size="lg" onClick={approval.onReturn}>
              <Undo2 aria-hidden />
              {decisionText.returnAction}
            </Button>
          )}
          {approval.onReject && (
            <Button variant="outline" size="lg" onClick={approval.onReject}>
              <Ban aria-hidden />
              {decisionText.rejectAction}
            </Button>
          )}
          <Button size="lg" onClick={approval.onApprove}>
            <Check aria-hidden />
            {actionLabel.confirm}
          </Button>
        </>
      ) : role.approve ? (
        <Inert primary icon={Lock} label={actionLabel.confirm} reason={t.approverOnly} />
      ) : (
        // not an action for this role: say who decides instead
        <span className="text-text-2 inline-flex items-center gap-1.5 px-1 text-sm">
          <Clock aria-hidden className="size-4" />
          {reviewText.awaitingApprover}
        </span>
      )
    ) : status === "APPROVED_READY" ? (
      approval.onExport ? (
        <Button size="lg" onClick={approval.onExport}>
          <Download aria-hidden />
          {t.export}
        </Button>
      ) : (
        role.export && <Inert primary icon={Download} label={t.export} reason={t.noExport} />
      )
    ) : status === "EXPORTED" ? (
      <Button
        variant="outline"
        size="lg"
        aria-disabled={approval.pending}
        onClick={() => approval.pending || approval.onReExport()}
      >
        <Download aria-hidden />
        {t.reExport}
      </Button>
    ) : (
      role.approve && (
        <Inert
          primary
          icon={Lock}
          label={actionLabel.confirm}
          reason={status === "PROCESSING" ? t.stillProcessing : t.blocked}
        />
      )
    );
  return (
    <>
      {recheck && (
        <Button
          variant="outline"
          size="lg"
          aria-disabled={recheck.pending}
          onClick={() => recheck.pending || recheck.onClick()}
        >
          <RefreshCw
            aria-hidden
            className={recheck.pending ? "motion-safe:animate-spin" : undefined}
          />
          {recheck.pending ? t.rechecking : t.recheck}
        </Button>
      )}
      {onUpload && (
        <Button variant="outline" size="lg" onClick={onUpload}>
          <Upload aria-hidden />
          {t.upload}
        </Button>
      )}
      <Button
        variant="outline"
        size="lg"
        aria-disabled={approval.pending}
        onClick={() => approval.pending || approval.onReport()}
      >
        <FileText aria-hidden />
        {t.report}
      </Button>
      {primary}
    </>
  );
}
