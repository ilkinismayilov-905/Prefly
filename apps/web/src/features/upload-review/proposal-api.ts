import { unwrap, type Schemas } from "@payproof/api-client";
import { api } from "@/lib/api";

export type Proposal = Schemas["UploadProposal"];
export type Kind = Schemas["UploadDocumentKind"];

const path = (sid: string) => ({ params: { path: { session_id: sid } } });

/** Classifies the CLEAN files; kinds a person set earlier are kept. */
export const classify = (sid: string) =>
  unwrap(api.POST("/v1/upload-sessions/{session_id}/classify", path(sid)));

export const getProposal = (sid: string, signal?: AbortSignal) =>
  unwrap(api.GET("/v1/upload-sessions/{session_id}/proposal", { ...path(sid), signal }));

/** A manual kind; the answer is the new proposal. */
export const setKind = (sid: string, fileId: string, kind: Kind) =>
  unwrap(
    api.PUT("/v1/upload-sessions/{session_id}/files/{file_id}/kind", {
      params: { path: { session_id: sid, file_id: fileId } },
      body: { kind },
    }),
  );
