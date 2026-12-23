"use client";

import type { Schemas } from "@payproof/api-client";
import { detailText as t, packageStatusLabel, reviewText, ui } from "@payproof/api-client/i18n";
import { PackageX } from "lucide-react";
import { useIsMutating } from "@tanstack/react-query";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useRef, useState } from "react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Banner, EmptyState } from "@/components/ui/layout";
import { Loading, SkeletonBar } from "@/components/ui/skeleton";
import { ReceivableSection } from "../../receivables/receivable-section";
import { fieldForCheck } from "../correction";
import {
  packageMutationKey,
  useDeletePackage,
  useReviewSignature,
  useValidate,
} from "../mutations";
import { usePackage } from "../queries";
import { groupChecks } from "../review";
import { useWide } from "../use-wide";
import { useCan } from "@/features/auth";
import { CommentPanel } from "@/features/comments";
import { CreateTaskDialog } from "@/features/tasks";
import { ActivityPanel } from "./activity-panel";
import { useApprovalFlow } from "./approval-flow";
import { AllocationPanel } from "./allocation-panel";
import { ComparisonPanel } from "./comparison-panel";
import { CorrectFieldDialog } from "./correct-field-dialog";
import { DecisionBanner } from "./decision-banner";
import { DocumentsPanel } from "./documents-panel";
import { EvidencePane, type SourceSelection } from "./evidence-pane";
import { EvidenceViewer } from "./evidence-viewer";
import { IssueList } from "./issue-list";
import { type Fixable } from "./issue-actions";
import { MatchBanner } from "./match-banner";
import { MatchDialog } from "./match-dialog";
import { PackageDuplicates } from "./package-duplicates";
import { PackageActions } from "./package-actions";
import { PackageHeader } from "./package-header";
import { ReadinessBanner } from "./readiness-banner";
import { UploadDialog } from "./upload-dialog";

export function PackageDetailScreen({ id }: { id: string }) {
  const pkg = usePackage(id);
  const [viewing, setViewing] = useState<{
    evidence: Schemas["Evidence"];
    label: string;
    signature?: boolean;
  } | null>(null);
  const [matching, setMatching] = useState(false);
  const approval = useApprovalFlow(pkg.data);
  const [uploading, setUploading] = useState<{
    type: "invoice" | "delivery" | "order";
    additional: boolean;
  } | null>(null);
  const [tasking, setTasking] = useState<Schemas["CheckResult"] | null>(null);
  const [correcting, setCorrecting] = useState<string | null>(null); // field id
  const sign = useReviewSignature(id);
  const validate = useValidate(id);
  const remove = useDeletePackage(id);
  const router = useRouter();
  const busy = useIsMutating({ mutationKey: packageMutationKey(id) });
  const role = { approve: useCan("APPROVE_PACKAGE"), export: useCan("EXPORT_PACKAGE") };
  // desktop: the evidence sits beside the discrepancies; narrower, a source opens full screen
  const [root, wide] = useWide(980);
  // where the user came from, so "back to the field" puts them exactly there
  const origin = useRef<HTMLElement | null>(null);
  const [picked, setPicked] = useState<string | null | undefined>(); // undefined: first issue
  const [pane, setPane] = useState<SourceSelection | null | undefined>(); // undefined: follow it
  // R-008: show the signature evidence; without one, the delivery note's first page (no invented quote)
  const reviewSignature = (p: Schemas["PackageDetail"]) => {
    const check = p.checks.find((c) => c.fix_hint === "review_signature");
    const delivery = p.documents.find((d) => d.type === "delivery")?.current;
    const evidence =
      check?.evidence[0] ??
      (delivery && { document_version_id: delivery.id, page: 1, quote: "", bbox: null });
    if (evidence) setViewing({ evidence, label: t.signature, signature: true });
  };

  const fix = (p: Schemas["PackageDetail"], hint: Fixable, check: Schemas["CheckResult"]) => {
    if (hint === "link_order") return setMatching(true);
    if (hint === "review_signature") return reviewSignature(p);
    if (hint === "upload_delivery") return setUploading({ type: "delivery", additional: false });
    if (hint === "upload_invoice") return setUploading({ type: "invoice", additional: false });
    // edit_field: the field the check's evidence points at (the panel hides the fix when none)
    const field = fieldForCheck(p, check);
    if (field) setCorrecting(field.id);
  };

  if (pkg.isPending)
    return (
      <Loading className="flex flex-col gap-4">
        <SkeletonBar className="h-4 w-48" />
        <SkeletonBar className="h-10 w-80" />
        <SkeletonBar className="h-20 w-full rounded-lg" />
        <SkeletonBar className="h-64 w-full rounded-lg" />
      </Loading>
    );
  if (pkg.isError)
    return pkg.error.status === 404 ? (
      <EmptyState
        icon={PackageX}
        title={t.notFoundTitle}
        description={t.notFoundBody}
        action={
          <Button asChild variant="outline">
            <Link href="/packages">{t.backToList}</Link>
          </Button>
        }
      />
    ) : (
      <Banner
        tone="danger"
        role="alert"
        title={ui.errorTitle}
        actions={
          <Button variant="outline" onClick={() => pkg.refetch()}>
            {ui.retry}
          </Button>
        }
      >
        {pkg.error.message}
      </Banner>
    );

  const p = pkg.data;
  const canEdit = p.permissions.can_edit;
  const field = p.fields.find((f) => f.id === correcting);
  const { issues } = groupChecks(p);
  const selected = issues.find(
    (c) => c.rule_id === (picked === undefined ? issues[0]?.rule_id : picked),
  );
  const firstSource = (c?: Schemas["CheckResult"]): SourceSelection | null =>
    c?.evidence[0] ? { evidence: c.evidence[0], label: `${c.rule_id} ${c.title}` } : null;
  const shown = pane === undefined ? firstSource(selected) : pane;
  const showSource = (selection: SourceSelection) => {
    origin.current = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    if (wide) setPane(selection);
    else setViewing(selection);
  };
  const returnToField = () => {
    const el = origin.current;
    if (!el?.isConnected) return;
    el.scrollIntoView({ block: "center" });
    el.focus();
  };
  const select = (c: Schemas["CheckResult"] | null) => {
    setPicked(c?.rule_id ?? null);
    setPane(firstSource(c ?? undefined));
  };
  const readOnly = !canEdit && !p.permissions.can_manage_tasks && !role.approve && !role.export;
  return (
    <div ref={root} className="flex flex-col gap-3">
      <PackageHeader
        pkg={p}
        readOnly={readOnly}
        actions={
          <PackageActions
            status={p.status}
            approval={approval.actions}
            role={role}
            onUpload={
              canEdit
                ? () =>
                    setUploading({
                      type: p.documents.some((d) => d.type === "delivery") ? "invoice" : "delivery",
                      additional: false,
                    })
                : undefined
            }
            recheck={
              canEdit
                ? {
                    pending: busy > 0,
                    onClick: () =>
                      validate.mutate(
                        { expected_version: p.version },
                        {
                          onSuccess: (next) =>
                            toast.success(
                              t.rechecked(next.version, packageStatusLabel[next.status]),
                            ),
                        },
                      ),
                  }
                : undefined
            }
          />
        }
      />
      <ReceivableSection packageId={id} packageStatus={p.status} />
      <ReadinessBanner pkg={p} onRefresh={() => pkg.refetch()} />
      <DecisionBanner pkg={p} />
      <MatchBanner pkg={p} onReview={canEdit ? () => setMatching(true) : undefined} />
      {p.status !== "PROCESSING" && <PackageDuplicates id={id} canEdit={canEdit} />}
      {/* while processing nothing is shown yet (prototype) */}
      {p.status !== "PROCESSING" && (
        <div
          className={
            wide
              ? "grid grid-cols-[minmax(0,55fr)_minmax(360px,45fr)] items-start gap-3"
              : "contents"
          }
        >
          <div className="flex min-w-0 flex-col gap-3">
            <IssueList
              pkg={p}
              selected={selected?.rule_id ?? null}
              onSelect={select}
              onSource={showSource}
              onFix={(hint, check) => fix(p, hint, check)}
              onTask={p.permissions.can_manage_tasks ? setTasking : undefined}
            />
            <ComparisonPanel
              pkg={p}
              onEvidence={(evidence, label) => showSource({ evidence, label })}
              onCorrect={canEdit ? setCorrecting : undefined}
            />
            <AllocationPanel pkg={p} />
            <DocumentsPanel
              pkg={p}
              onUpload={
                canEdit
                  ? (type, additional = false) => setUploading({ type, additional })
                  : undefined
              }
              onView={showSource}
            />
          </div>
          {wide && (
            <div className="sticky top-0 max-h-[calc(100dvh-var(--topbar-h)-48px)] min-h-0 [&>section]:max-h-full">
              <EvidencePane
                pkg={p}
                selection={shown}
                onOpenFull={setViewing}
                onReturn={returnToField}
                emptyMessage={
                  selected && !selected.evidence.length ? reviewText.noSources : undefined
                }
              />
            </div>
          )}
        </div>
      )}
      <EvidenceViewer
        pkg={p}
        evidence={viewing?.evidence ?? null}
        label={viewing?.label ?? ""}
        onClose={() => setViewing(null)}
        signature={
          viewing?.signature
            ? {
                pending: sign.isPending,
                onConfirm: () =>
                  sign.mutate(
                    { expected_version: p.version },
                    {
                      onSuccess: (next) => {
                        setViewing(null);
                        toast.success(t.signatureNoted(packageStatusLabel[next.status]));
                      },
                    },
                  ),
              }
            : undefined
        }
      />
      {matching && <MatchDialog pkg={p} open onOpenChange={setMatching} />}
      {approval.dialogs}
      {tasking && (
        <CreateTaskDialog
          pkg={p}
          check={tasking}
          open
          onOpenChange={(o) => o || setTasking(null)}
        />
      )}
      {uploading && (
        <UploadDialog
          pkg={p}
          open
          initialType={uploading.type}
          initialAdditional={uploading.additional}
          onOpenChange={(o) => o || setUploading(null)}
        />
      )}
      {field && (
        <CorrectFieldDialog
          pkg={p}
          field={field}
          open
          onOpenChange={(o) => o || setCorrecting(null)}
          onUploadInstead={() => {
            setCorrecting(null);
            setUploading({ type: "invoice", additional: false });
          }}
        />
      )}
      <CommentPanel packageId={id} />
      <ActivityPanel
        packageId={id}
        invoiceNumber={p.invoice_number ?? t.packageFallback}
        report={{ onClick: approval.actions.onReport, pending: approval.actions.pending }}
        // can_delete = role AND state (never approved or exported); the server checks again
        onDelete={
          p.permissions.can_delete
            ? () =>
                remove.mutateAsync({ expected_version: p.version }).then(() => {
                  router.push("/packages");
                  toast.success(t.deleted(p.invoice_number ?? t.packageFallback));
                })
            : undefined
        }
      />
    </div>
  );
}
