"use client";

import { Banner, PageHeader, Panel } from "@/components/ui/layout";
import { useCan } from "@/features/auth";
import { useCustomers } from "@/features/customers";
import { NewPackageButton } from "@/features/packages";
import { useAssignableUsers } from "@/features/users";
import { screenText as t } from "../texts-screen";
import { selectText } from "../texts-select";
import { useUploadReview } from "../use-upload-review";
import { FileDropzone } from "./file-dropzone";
import { FilePreview } from "./file-preview";
import { GroupConfirm } from "./group-confirm";
import { GroupingView } from "./grouping-view";
import { KindSelect } from "./kind-select";
import { UploadFileList } from "./upload-file-list";

/**
 * Smart Upload: choose many files, see what was recognised, fix kinds by hand, then confirm each
 * invoice group. The simple three-field form stays in the header as the fallback.
 */
export function UploadReviewScreen() {
  const allowed = useCan("EDIT_PACKAGE");
  const r = useUploadReview();
  const customers = useCustomers().data ?? [];
  const users = useAssignableUsers().data ?? [];
  if (!allowed) return <Banner tone="warning" role="alert" title={t.noAccess} />;
  const classified = new Map(r.proposal?.files.map((f) => [f.file_id, f]));
  return (
    <>
      <PageHeader title={t.title} description={t.description} actions={<NewPackageButton />} />
      <div className="flex flex-col gap-4">
        <FileDropzone busy={r.uploading} onFiles={(files) => r.upload(files)} />
        <p role="status" aria-live="polite" className="text-text-2 text-sm">
          {r.uploading ? selectText.checking : r.status}
        </p>
        <Panel title={selectText.listTitle}>
          <UploadFileList
            files={r.files}
            onRemove={(f) => r.remove(f)}
            extra={(f) => {
              const c = classified.get(f.id);
              return (
                <>
                  {c && (
                    <KindSelect file={c} onChange={(kind) => r.changeKind({ id: f.id, kind })} />
                  )}
                  <FilePreview file={r.local[f.id]} name={f.file_name} />
                </>
              );
            }}
          />
        </Panel>
        {r.proposal && (
          <GroupingView
            proposal={r.proposal}
            renderGroup={(g) => (
              <GroupConfirm
                group={g}
                files={r.proposal!.files}
                customers={customers.map((c) => ({ id: c.id, label: c.name }))}
                users={users.map((u) => ({ id: u.id, label: `${u.full_name} — ${u.title}` }))}
                choice={r.choiceOf(g)}
                taken={r.takenBy(g)}
                pending={r.confirmingId === g.invoice_file_id}
                message={r.outcomes[g.invoice_file_id]}
                onChange={(c) => r.setChoice(g, c)}
                onConfirm={() => r.confirm({ group: g })}
              />
            )}
          />
        )}
      </div>
    </>
  );
}
