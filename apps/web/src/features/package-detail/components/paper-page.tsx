import type { Schemas } from "@payproof/api-client";
import { detailText as t, documentTypeLabel, reviewText } from "@payproof/api-client/i18n";
import { cn } from "@/lib/utils";
import { pageQuotes } from "../review";

type Pkg = Schemas["PackageDetail"];

/**
 * Mock mode has no real files: show the page as the text the system read from it — every
 * evidence quote of this version and page — with the cited one marked. No invented layout,
 * coordinates or values (prototype `.paper`).
 */
export function PaperPage({
  pkg,
  version,
  docType,
  evidence,
}: {
  pkg: Pkg;
  version: Schemas["DocumentVersion"];
  docType: Schemas["DocumentType"];
  evidence: Schemas["Evidence"];
}) {
  const quotes = pageQuotes(pkg, version.id, evidence.page);
  if (evidence.quote && !quotes.includes(evidence.quote)) quotes.unshift(evidence.quote);
  return (
    <div
      className={cn(
        "bg-paper text-paper-ink border-paper-line rounded-sm border p-5 text-[12.5px] leading-relaxed",
        version.source_kind === "scan" && "bg-paper-scan",
      )}
    >
      <div className="border-paper-ink mb-3 flex justify-between gap-4 border-b pb-2">
        <span>
          {`${t.buyer}: `}
          <b>{pkg.customer.name}</b>
        </span>
        <div className="text-right text-[11px] font-semibold tracking-wide uppercase">
          {documentTypeLabel[docType]}
          <b className="block text-[13px] tracking-normal normal-case">{version.file_name}</b>
        </div>
      </div>
      {quotes.length ? (
        <ul className="flex flex-col gap-1">
          {quotes.map((q) =>
            q === evidence.quote ? (
              <li key={q}>
                <mark className="bg-paper-hl ring-paper-hl-ring rounded-sm px-1 text-inherit ring-1">
                  {q}
                </mark>
              </li>
            ) : (
              <li key={q}>{q}</li>
            ),
          )}
        </ul>
      ) : (
        <p className="text-paper-muted">{reviewText.noPageText}</p>
      )}
      <div className="border-paper-line text-paper-muted mt-3 flex justify-between border-t border-dashed pt-2 text-[10.5px] tabular-nums">
        <span>{t.page(evidence.page)}</span>
        <span>{`${version.file_name} · v${version.version_no}`}</span>
      </div>
    </div>
  );
}
