// Smart Upload intake (B-39a): temporary upload sessions of the caller.
// shortcut: the mock judges files by extension and never quarantines — the real API scans the
// content (magic bytes, encryption, active content); a ZIP is REJECTED here as there.
import { http, HttpResponse } from "msw";
import { MockError } from "../domain/audit";
import type { MockDb } from "../store";
import {
  badRequest,
  currentUser,
  json,
  notFound,
  requirePermission,
  route,
  type Ctx,
} from "./http";
import { form } from "./multipart";

interface IntakeFile {
  id: string;
  file_name: string;
  size_bytes: number;
  sha256: string;
  detected_mime: string | null;
  pages: number | null;
  status: "CLEAN" | "REJECTED";
  reason: "ARCHIVE_NOT_SUPPORTED" | "UNSUPPORTED_TYPE" | "FILE_TOO_LARGE" | "EMPTY_FILE" | null;
  created_at: string;
}
interface IntakeSession {
  id: string;
  user_id: string;
  created_at: string;
  expires_at: string;
  files: IntakeFile[];
}

const TTL_MS = 24 * 3600_000;
const MAX_BYTES = 20 * 1024 * 1024;
const MIME: Record<string, string> = {
  pdf: "application/pdf",
  png: "image/png",
  jpg: "image/jpeg",
  jpeg: "image/jpeg",
  csv: "text/csv",
  xlsx: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
};
const noContent = () => new HttpResponse(null, { status: 204 });

async function sha256(data: ArrayBuffer): Promise<string> {
  const digest = await crypto.subtle.digest("SHA-256", data);
  return [...new Uint8Array(digest)].map((b) => b.toString(16).padStart(2, "0")).join("");
}

async function scanned(db: MockDb, file: File): Promise<IntakeFile> {
  const name = (file.name || "fayl").split(/[\\/]/).pop()!.slice(0, 255);
  const ext = name.includes(".") ? name.split(".").pop()!.toLowerCase() : "";
  const mime = MIME[ext] ?? null;
  const reason =
    file.size === 0
      ? "EMPTY_FILE"
      : file.size > MAX_BYTES
        ? "FILE_TOO_LARGE"
        : ext === "zip"
          ? "ARCHIVE_NOT_SUPPORTED"
          : mime
            ? null
            : "UNSUPPORTED_TYPE";
  return {
    id: crypto.randomUUID(),
    file_name: name,
    size_bytes: file.size,
    sha256: await sha256(await file.arrayBuffer()),
    detected_mime: reason ? null : mime,
    // shortcut: no PDF parsing — a PDF or image counts as one page
    pages: !reason && (mime === "application/pdf" || mime?.startsWith("image/")) ? 1 : null,
    status: reason ? "REJECTED" : "CLEAN",
    reason,
    created_at: db.nowIso(),
  };
}

export const intakeHandlers = (ctx: Ctx) => {
  const sessions = new Map<string, IntakeSession>();
  // another member's session, a missing one and an expired one are all 404 (only the owner learns it expired)
  const owned = (db: MockDb, request: Request, sid: unknown) => {
    const user = currentUser(db, request);
    requirePermission(user, "EDIT_PACKAGE");
    const s = sessions.get(String(sid));
    if (!s || s.user_id !== user.id) throw notFound();
    if (Date.parse(s.expires_at) <= Date.parse(db.nowIso()))
      throw new MockError(
        "NOT_FOUND",
        {
          az: "Yükləmə sessiyasının vaxtı bitib — faylları yenidən yükləyin.",
          en: "The upload session has expired — upload the files again.",
        },
        404,
        { reason: "SESSION_EXPIRED" },
      );
    return s;
  };
  return [
    http.post(
      "*/v1/upload-sessions",
      route(ctx, ({ request }, db) => {
        const user = currentUser(db, request);
        requirePermission(user, "EDIT_PACKAGE");
        const now = db.nowIso();
        const expires = new Date(Date.parse(now) + TTL_MS).toISOString().replace(".000Z", "Z");
        const s = {
          id: crypto.randomUUID(),
          user_id: user.id,
          created_at: now,
          expires_at: expires,
          files: [],
        };
        sessions.set(s.id, s);
        return json({ id: s.id, created_at: s.created_at, expires_at: s.expires_at }, 201);
      }),
    ),
    http.get(
      "*/v1/upload-sessions/:session_id/files",
      route(ctx, ({ request, params }, db) =>
        json({ items: owned(db, request, params.session_id).files }),
      ),
    ),
    http.post(
      "*/v1/upload-sessions/:session_id/files",
      route(ctx, async ({ request, params }, db) => {
        const s = owned(db, request, params.session_id);
        const files = (await form(request))
          .getAll("files")
          .filter((f): f is File => f instanceof Blob);
        if (files.length < 1 || files.length > 20)
          throw new MockError(
            "VALIDATION_ERROR",
            badRequest("Bir sorğuda 1–20 fayl göndərilə bilər."),
            422,
            {
              max_files: 20,
            },
          );
        if (s.files.length + files.length > 50)
          throw new MockError(
            "VALIDATION_ERROR",
            badRequest("Bir sessiyada ən çox 50 fayl ola bilər."),
            422,
            {
              max_files: 50,
            },
          );
        const added = [];
        for (const f of files) added.push(await scanned(db, f));
        s.files.push(...added);
        return json({ items: added }, 201);
      }),
    ),
    http.delete(
      "*/v1/upload-sessions/:session_id/files/:file_id",
      route(ctx, ({ request, params }, db) => {
        const s = owned(db, request, params.session_id);
        const i = s.files.findIndex((f) => f.id === params.file_id);
        if (i < 0) throw notFound();
        s.files.splice(i, 1);
        return noContent();
      }),
    ),
  ];
};
