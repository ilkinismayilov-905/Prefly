import type { Schemas } from "@payproof/api-client";
import { formatDateTime } from "@payproof/api-client/format";
import {
  detailText as t,
  documentsText as d,
  documentTypeLabel,
  reviewText,
} from "@payproof/api-client/i18n";
import {
  ChevronRight,
  Info,
  Eye,
  FileText,
  Link2,
  ShoppingCart,
  Truck,
  Upload,
  type LucideIcon,
} from "lucide-react";
import type { ReactNode } from "react";
import { DocumentStatusBadge, StatusBadge } from "@/components/status/status-badges";
import { Button } from "@/components/ui/button";
import { Panel } from "@/components/ui/layout";
import { cn } from "@/lib/utils";
import type { SourceSelection } from "./evidence-pane";

type Pkg = Schemas["PackageDetail"];
type DocType = Schemas["DocumentType"];
/** Absent: the role may not upload (the server checks it again). */
type OnUpload =
  ((type: "invoice" | "delivery" | "order", additional?: boolean) => void) | undefined;

// absent for a role that may not upload: nothing to offer, the server checks again anyway
const UploadButton = ({ label, onClick }: { label: string; onClick?: () => void }) =>
  onClick ? (
    <Button variant="outline" size="sm" onClick={onClick}>
      <Upload aria-hidden />
      {label}
    </Button>
  ) : null;

const TYPES: DocType[] = ["invoice", "order", "delivery"];
const ICON: Record<DocType, LucideIcon> = {
  invoice: FileText,
  order: ShoppingCart,
  delivery: Truck,
};
const provenance = (v: Schemas["DocumentVersion"]) =>
  `${v.uploaded_by.full_name} · ${formatDateTime(v.uploaded_at)}`;
const Tag = ({ children }: { children: ReactNode }) => (
  <span className="bg-surface-2 text-text-2 border-border rounded-sm border px-1.5 py-px text-[11px] font-bold">
    {children}
  </span>
);

/** Every order linked to the package (several POs), the primary first. */
function LinkedOrders({ pkg }: { pkg: Pkg }) {
  const orders = pkg.link.orders ?? [];
  if (orders.length < 2) return null;
  return (
    <section aria-label={d.linkedOrders} className="text-sm">
      <h3 className="mb-1 font-bold">{d.linkedOrders}</h3>
      <ul className="flex flex-wrap gap-1.5">
        {orders.map((o, i) => (
          <li key={o.order_id}>
            <Tag>{i === 0 ? `${o.po_number} (${d.primary})` : o.po_number}</Tag>
          </li>
        ))}
      </ul>
    </section>
  );
}

function Missing({ type, pkg, onUpload }: { type: DocType; pkg: Pkg; onUpload: OnUpload }) {
  // R-007 is the only document rule; "no document" must never read as "document unreadable"
  const required = type === "delivery" && pkg.requirement_set.require_delivery;
  const Icon = ICON[type];
  const label = documentTypeLabel[type];
  return (
    <article
      aria-label={label}
      className={cn(
        "rounded-md border-[1.5px] border-dashed p-3",
        required ? "border-danger/55 bg-danger-bg" : "border-border bg-surface-2",
      )}
    >
      <div className="flex gap-2">
        <Icon aria-hidden className="text-brand mt-px size-5 shrink-0" />
        <div>
          <div className="text-sm font-semibold">{d.missing(label)}</div>
          <div className="text-text-3 text-xs">
            {required ? d.required(pkg.requirement_set.version) : d.notRequired}
          </div>
        </div>
      </div>
      {required && onUpload && (
        <div className="mt-2">
          <UploadButton label={d.upload} onClick={onUpload && (() => onUpload("delivery"))} />
        </div>
      )}
    </article>
  );
}

function DocumentCard({
  doc,
  pkg,
  index,
  onUpload,
  onView,
}: {
  doc: Schemas["Document"];
  /** 1-based position among documents of the same type. */
  index: number;
  pkg: Pkg;
  onUpload: OnUpload;
  onView: (selection: SourceSelection) => void;
}) {
  const v = doc.current;
  const Icon = ICON[doc.type];
  const typeLabel = documentTypeLabel[doc.type];
  const label = index > 1 ? d.additionalOf(typeLabel, index) : typeLabel;
  const awaitingLink = doc.type === "order" && !pkg.link.confirmed;
  return (
    <article aria-label={label} className="border-border bg-surface rounded-md border p-3">
      <div className="flex gap-2">
        <Icon aria-hidden className="text-brand mt-px size-5 shrink-0" />
        <div className="min-w-0 grow">
          <div className="flex items-center justify-between gap-2">
            <span className="text-sm font-bold">{label}</span>
            <Tag>{`v${v.version_no}`}</Tag>
          </div>
          <div className="text-sm font-semibold break-all">{v.file_name}</div>
          <div className="my-1 flex flex-wrap items-center gap-1.5">
            {awaitingLink ? (
              <StatusBadge tone="warning" icon={Link2} label={d.awaitingLink} />
            ) : (
              <DocumentStatusBadge status={v.status} />
            )}
            <Tag>{d.source[v.source_kind]}</Tag>
          </div>
          <div className="text-text-3 text-xs">{`${provenance(v)} · hash ${v.sha256.slice(0, 8)}`}</div>
        </div>
      </div>
      <div className="mt-2 flex flex-wrap gap-1.5">
        <Button
          variant="outline"
          size="sm"
          aria-label={reviewText.viewDocument(label)}
          // the file's first page; no quote is invented for it
          onClick={() =>
            onView({
              evidence: { document_version_id: v.id, page: 1, quote: "", bbox: null },
              label: `${label} · ${v.file_name}`,
            })
          }
        >
          <Eye aria-hidden />
          {d.view}
        </Button>
        {doc.type !== "order" && onUpload && (
          <UploadButton
            label={d.newVersion}
            onClick={() => onUpload(doc.type as "invoice" | "delivery")}
          />
        )}
      </div>
      {doc.history.length > 0 && (
        <details className="group mt-1.5">
          <summary className="text-text-2 flex cursor-pointer list-none items-center gap-1 py-1 text-xs font-semibold">
            <ChevronRight
              aria-hidden
              className="size-3.5 transition-transform group-open:rotate-90"
            />
            {d.history(doc.history.length)}
          </summary>
          <ul>
            {doc.history.map((old) => (
              <li
                key={old.id}
                className="border-border text-text-2 border-t border-dashed py-1.5 text-xs"
              >
                {`v${old.version_no} · ${old.file_name}`}
                <div className="text-text-3">{provenance(old)}</div>
              </li>
            ))}
          </ul>
        </details>
      )}
    </article>
  );
}

/** Documents and their versions (prototype `docsPanel`). */
export function DocumentsPanel({
  pkg,
  onUpload,
  onView,
}: {
  pkg: Pkg;
  onUpload?: OnUpload;
  onView: (selection: SourceSelection) => void;
}) {
  return (
    <Panel title={t.documents} className="flex flex-col gap-3 [grid-area:docs]">
      {TYPES.flatMap((type) => {
        const docs = pkg.documents.filter((x) => x.type === type);
        return docs.length ? (
          docs.map((doc, i) => (
            <DocumentCard
              key={doc.id}
              doc={doc}
              pkg={pkg}
              index={i + 1}
              onUpload={onUpload}
              onView={onView}
            />
          ))
        ) : (
          <Missing key={type} type={type} pkg={pkg} onUpload={onUpload} />
        );
      })}
      <LinkedOrders pkg={pkg} />
      {onUpload && (
        <div className="flex flex-wrap gap-1.5">
          <UploadButton label={d.addOrder} onClick={() => onUpload("order", true)} />
          <UploadButton label={d.addDelivery} onClick={() => onUpload("delivery", true)} />
        </div>
      )}
      {/* AI does extraction only; a prepared mock result must never pass for live AI analysis */}
      {process.env.NEXT_PUBLIC_API_MOCK === "1" && (
        <p className="text-text-3 flex gap-1.5 text-xs">
          <Info aria-hidden className="size-4 shrink-0" />
          {t.mockExtraction}
        </p>
      )}
    </Panel>
  );
}
