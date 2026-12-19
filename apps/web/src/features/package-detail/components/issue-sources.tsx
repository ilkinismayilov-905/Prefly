import type { Schemas } from "@payproof/api-client";
import { documentTypeLabel, reviewText as t } from "@payproof/api-client/i18n";
import { FileText } from "lucide-react";
import { documentRef } from "../document-ref";
import { sourceOf } from "../review";
import type { SourceSelection } from "./evidence-pane";

type Pkg = Schemas["PackageDetail"];
type Check = Schemas["CheckResult"];

/** Where the check's evidence points: one button per cited document page. */
export function Sources({
  pkg,
  check,
  onSource,
}: {
  pkg: Pkg;
  check: Check;
  onSource: (selection: SourceSelection) => void;
}) {
  if (!check.evidence.length) return <p className="text-text-3 text-xs">{t.noSources}</p>;
  return (
    <ul className="flex flex-col gap-1">
      {check.evidence.map((e, i) => {
        const src = sourceOf(pkg, e.document_version_id);
        const type = src ? documentTypeLabel[src.doc.type] : t.sources;
        // the concrete PO / delivery note, not just the document kind
        const ref = documentRef(pkg, e.document_version_id);
        const doc = ref ? `${type} ${ref}` : type;
        return (
          <li key={i}>
            <button
              type="button"
              onClick={() => onSource({ evidence: e, label: `${check.rule_id} ${check.title}` })}
              className="border-border hover:bg-surface-2 focus-visible:ring-ring flex w-full items-start gap-2 rounded-md border px-2 py-1.5 text-left text-xs outline-none focus-visible:ring-2 pointer-coarse:min-h-11"
            >
              <FileText aria-hidden className="text-brand mt-px size-3.5 shrink-0" />
              <span className="min-w-0">
                <span className="font-medium tabular-nums">{t.sourceOf(doc, e.page)}</span>
                {e.quote && <q className="text-text-2 block truncate">{e.quote}</q>}
              </span>
            </button>
          </li>
        );
      })}
    </ul>
  );
}
