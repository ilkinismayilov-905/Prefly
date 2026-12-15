import type { Schemas } from "@payproof/api-client";
import { evidenceText as t, reviewText } from "@payproof/api-client/i18n";
import { PenLine } from "lucide-react";
import { Banner } from "@/components/ui/layout";
import { sourceOf } from "../review";
import { PaperPage } from "./paper-page";
import { SourceFile } from "./source-file";

type Pkg = Schemas["PackageDetail"];

/**
 * What an evidence says about its source, honestly: an older version, a scan, a missing
 * highlight — then the quote and the page itself (the real file, or in mock mode the read text).
 */
export function SourcePreview({
  pkg,
  evidence,
  source,
  signature = false,
}: {
  pkg: Pkg;
  evidence: Schemas["Evidence"];
  source: NonNullable<ReturnType<typeof sourceOf>>;
  signature?: boolean;
}) {
  const mock = process.env.NEXT_PUBLIC_API_MOCK === "1";
  return (
    <div className="flex flex-col gap-2">
      {!source.current && (
        <Banner
          tone="warning"
          title={t.oldVersion(source.version.version_no, source.doc.current.version_no)}
        />
      )}
      {source.version.source_kind === "scan" && <Banner tone="warning" title={t.scan} />}
      {signature && (
        <Banner tone="warning" icon={PenLine} title={t.signatureTitle}>
          {t.signatureBody}
        </Banner>
      )}
      {!evidence.bbox && evidence.quote && <Banner tone="neutral" title={t.noBbox} />}
      {evidence.quote && (
        <figure>
          <figcaption className="text-text-3 text-xs">{t.quote}</figcaption>
          <blockquote className="border-brand mt-1 border-l-2 pl-3 text-sm">
            {evidence.quote}
          </blockquote>
        </figure>
      )}
      {mock ? (
        <>
          <p className="text-text-3 text-xs">{reviewText.pageTextOnly}</p>
          <PaperPage
            pkg={pkg}
            version={source.version}
            docType={source.doc.type}
            evidence={evidence}
          />
        </>
      ) : (
        <SourceFile
          versionId={source.version.id}
          fileName={source.version.file_name}
          page={evidence.page}
          bbox={evidence.bbox}
        />
      )}
    </div>
  );
}
