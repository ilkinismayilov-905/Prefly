import type { Schemas } from "@payproof/api-client";
import {
  detailText,
  documentTypeLabel,
  evidenceText,
  reviewText as t,
} from "@payproof/api-client/i18n";
import { ArrowLeft, FileSearch, Maximize2, ZoomIn, ZoomOut } from "lucide-react";
import { useId, useState } from "react";
import { Button } from "@/components/ui/button";
import { sourceOf } from "../review";
import { SourcePreview } from "./source-preview";

const ZOOM_STEPS = [75, 100, 125, 150, 200] as const;

export interface SourceSelection {
  evidence: Schemas["Evidence"];
  /** What the source is shown for: the field or the check's title. */
  label: string;
}

/**
 * Desktop: the evidence beside the discrepancy list. It follows the selection and never shows
 * a source the server did not reference; "open full screen" is the same view, larger.
 */
export function EvidencePane({
  pkg,
  selection,
  onOpenFull,
  onReturn,
  emptyMessage = t.evidenceEmpty,
}: {
  pkg: Schemas["PackageDetail"];
  selection: SourceSelection | null;
  /** Without a selection: why nothing is shown (e.g. the selected result cites no source). */
  emptyMessage?: string;
  onOpenFull: (selection: SourceSelection) => void;
  /** Returns to the field the source was opened from. */
  onReturn?: () => void;
}) {
  const headingId = useId();
  // The zoom belongs to one selection: another source starts at 100% again.
  const zoomKey = selection
    ? `${selection.evidence.document_version_id}:${selection.evidence.page}`
    : "";
  const [zoom, setZoom] = useState({ key: zoomKey, pct: 100 });
  const pct = zoom.key === zoomKey ? zoom.pct : 100;
  const idx = ZOOM_STEPS.indexOf(pct as (typeof ZOOM_STEPS)[number]);
  const source = selection && sourceOf(pkg, selection.evidence.document_version_id);
  return (
    <section
      aria-labelledby={headingId}
      className="bg-surface border-border flex min-w-0 flex-col rounded-md border"
    >
      <div className="border-border flex items-start justify-between gap-2 border-b px-3 py-2">
        {/* only this line is announced: a screen reader learns which source is now shown */}
        <div className="min-w-0" aria-live="polite">
          <h2 id={headingId} className="text-sm font-semibold">
            {t.evidence}
          </h2>
          {selection && source && (
            <p className="text-text-2 truncate text-xs tabular-nums">
              {`${documentTypeLabel[source.doc.type]} · ${source.version.file_name} · v${source.version.version_no} · ${detailText.page(selection.evidence.page)}`}
            </p>
          )}
        </div>
        {selection && source && (
          <div className="flex shrink-0 flex-wrap items-center justify-end gap-1">
            <Button
              variant="ghost"
              size="sm"
              aria-label={evidenceText.zoomOut}
              disabled={idx === 0}
              onClick={() => setZoom({ key: zoomKey, pct: ZOOM_STEPS[idx - 1]! })}
            >
              <ZoomOut aria-hidden className="size-4" />
            </Button>
            <Button
              variant="ghost"
              size="sm"
              aria-label={evidenceText.zoomLevel(pct)}
              onClick={() => setZoom({ key: zoomKey, pct: 100 })}
            >
              {`${pct}%`}
            </Button>
            <Button
              variant="ghost"
              size="sm"
              aria-label={evidenceText.zoomIn}
              disabled={idx === ZOOM_STEPS.length - 1}
              onClick={() => setZoom({ key: zoomKey, pct: ZOOM_STEPS[idx + 1]! })}
            >
              <ZoomIn aria-hidden className="size-4" />
            </Button>
            {onReturn && (
              <Button variant="ghost" size="sm" onClick={onReturn}>
                <ArrowLeft aria-hidden />
                {evidenceText.returnToSource}
              </Button>
            )}
            <Button variant="ghost" size="sm" onClick={() => onOpenFull(selection)}>
              <Maximize2 aria-hidden />
              {t.openFull}
            </Button>
          </div>
        )}
      </div>
      <div className="min-h-0 overflow-auto p-3">
        {!selection && (
          <p className="text-text-3 flex items-start gap-2 text-sm">
            <FileSearch aria-hidden className="mt-0.5 size-4 shrink-0" />
            {emptyMessage}
          </p>
        )}
        {selection && !source && (
          <div className="flex flex-col gap-2 text-sm">
            <p className="font-medium">{evidenceText.notFound}</p>
            {selection.evidence.quote && (
              <blockquote className="border-brand border-l-2 pl-3">
                {selection.evidence.quote}
              </blockquote>
            )}
          </div>
        )}
        {selection && source && (
          <>
            <p className="text-text-3 mb-2 text-xs">{selection.label}</p>
            <div style={{ zoom: pct / 100 }}>
              <SourcePreview pkg={pkg} evidence={selection.evidence} source={source} />
            </div>
          </>
        )}
      </div>
    </section>
  );
}
