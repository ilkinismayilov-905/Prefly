import { unwrap, type Schemas } from "@payproof/api-client";
import { api } from "@/lib/api";

export type IntakeFile = Schemas["UploadSessionFile"];

export const intakeKeys = {
  files: (sid: string) => ["intake", sid, "files"] as const,
  proposal: (sid: string) => ["intake", sid, "proposal"] as const,
};

/** The contract takes 1–20 files per request. */
export const BATCH = 20;

export const createSession = () => unwrap(api.POST("/v1/upload-sessions"));

const path = (sid: string) => ({ params: { path: { session_id: sid } } });

/** Sends the files in batches of 20 (multipart `files[]`); returns every file with its scan state. */
export async function addFiles(sid: string, files: File[]): Promise<IntakeFile[]> {
  const added: IntakeFile[] = [];
  for (let i = 0; i < files.length; i += BATCH) {
    const batch = files.slice(i, i + BATCH);
    const body = await unwrap(
      api.POST("/v1/upload-sessions/{session_id}/files", {
        ...path(sid),
        body: { files: [] },
        bodySerializer: () => {
          const form = new FormData();
          batch.forEach((f) => form.append("files", f));
          return form;
        },
      }),
    );
    added.push(...body.items);
  }
  return added;
}

export const listFiles = (sid: string, signal?: AbortSignal) =>
  unwrap(api.GET("/v1/upload-sessions/{session_id}/files", { ...path(sid), signal }));

export const removeFile = (sid: string, fileId: string) =>
  unwrap(
    api.DELETE("/v1/upload-sessions/{session_id}/files/{file_id}", {
      params: { path: { session_id: sid, file_id: fileId } },
    }),
  );

/** Only CLEAN files may be classified, previewed or grouped. */
export const isUsable = (f: Pick<IntakeFile, "status">) => f.status === "CLEAN";
