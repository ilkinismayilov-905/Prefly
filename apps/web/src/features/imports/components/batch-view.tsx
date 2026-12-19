import type { Schemas } from "@payproof/api-client";
import type { Tone } from "@payproof/design-tokens";
import type { ColumnDef } from "@tanstack/react-table";
import {
  CircleCheck,
  CircleHelp,
  CircleMinus,
  CircleX,
  Clock,
  Copy,
  RefreshCw,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";
import Link from "next/link";
import { StatusBadge } from "@/components/status/status-badges";
import { DataTable } from "@/components/ui/data-table";
import { Banner } from "@/components/ui/layout";
import { selectText } from "@/features/upload-review/texts-select";
import { batchText as t } from "../texts-batch";

type Batch = Schemas["ImportBatch"];
type Item = Schemas["ImportBatchItem"];
type Progress = Schemas["ImportBatchProgress"];

const META: Record<Item["status"], { tone: Tone; icon: LucideIcon }> = {
  QUEUED: { tone: "neutral", icon: Clock },
  PROCESSING: { tone: "info", icon: RefreshCw },
  READY: { tone: "success", icon: CircleCheck },
  DUPLICATE: { tone: "warning", icon: Copy },
  NEEDS_REVIEW: { tone: "warning", icon: CircleHelp },
  FAILED: { tone: "danger", icon: CircleX },
  CANCELLED: { tone: "neutral", icon: CircleMinus },
};
const COUNTERS = [
  "processing",
  "ready",
  "duplicate",
  "needs_review",
  "failed",
  "queued",
  "cancelled",
] as const satisfies readonly (keyof Progress)[];

/** Azerbaijani text for a reason code: import-only codes here, scan codes from the upload texts. */
export function reasonLabel(reason: Item["reason"]): string {
  if (!reason) return t.noReason;
  const own = (t.reason as Record<string, string>)[reason];
  return own ?? (selectText.reason as Record<string, string>)[reason] ?? reason;
}

const columns = (): ColumnDef<Item>[] => [
  {
    id: "file",
    header: t.col.file,
    cell: ({ row: { original: i } }) => (
      <div className="max-w-[360px] text-sm break-words">
        {i.file_name}
        {i.archive_name && <div className="text-text-3 text-xs">{t.archive(i.archive_name)}</div>}
      </div>
    ),
  },
  {
    id: "status",
    header: t.col.status,
    cell: ({ row: { original: i } }) => (
      <StatusBadge {...META[i.status]} label={t.status[i.status]} />
    ),
  },
  {
    id: "reason",
    header: t.col.reason,
    cell: ({ row: { original: i } }) => (
      <span className="text-text-2 text-sm">{reasonLabel(i.reason)}</span>
    ),
  },
  {
    id: "package",
    header: t.col.package,
    cell: ({ row: { original: i } }) =>
      i.package_id ? (
        <Link
          href={`/packages/${i.package_id}`}
          className="text-brand text-sm underline-offset-2 hover:underline"
        >
          {t.openPackage}
        </Link>
      ) : null,
  },
];

/** Server counters (never recomputed here) and the item list with a reason for every problem. */
export function BatchView({ data }: { data: Batch }) {
  const p = data.batch.progress;
  return (
    <div className="space-y-4">
      <Banner tone="brand" title={t.notice} />
      <section
        aria-label={t.countersLabel}
        className="bg-surface border-border rounded-lg border p-3"
      >
        <p className="text-text-2 mb-2 text-sm">{t.total(p.done, p.total)}</p>
        <ul className="grid grid-cols-2 gap-2 sm:grid-cols-4 lg:grid-cols-7">
          {COUNTERS.map((k) => (
            <li key={k} className="border-border rounded-md border px-3 py-2">
              <span className="block text-xl font-semibold tabular-nums">{p[k]}</span>
              <span className="text-text-2 text-xs">{t.counter[k]}</span>
            </li>
          ))}
        </ul>
      </section>
      <div className="bg-surface border-border min-w-0 rounded-lg border">
        <DataTable
          caption={t.caption}
          columns={columns()}
          data={data.items}
          getRowId={(i) => i.id}
          empty={<p className="text-text-2 p-6 text-center text-sm">{t.empty}</p>}
        />
      </div>
    </div>
  );
}
