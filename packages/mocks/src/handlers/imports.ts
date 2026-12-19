// Bulk import (B-40a): batches of the caller's company.
// shortcut: the mock has no worker and does not unpack archives — a supported file stays QUEUED
// (the batch stays PROCESSING), a ZIP is FAILED with ARCHIVE_NOT_SUPPORTED, anything else
// UNSUPPORTED_TYPE; no package is created. The real API expands ZIPs under strict limits,
// scans every file and processes the items in the background (W-40 builds on the real API).
import { HttpResponse, http } from "msw";
import { MockError } from "../domain/audit";
import { tr } from "../i18n";
import { id } from "../ids";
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

const SUPPORTED = /\.(pdf|png|jpe?g|csv|xlsx)$/i;
type Status =
  "QUEUED" | "PROCESSING" | "READY" | "DUPLICATE" | "NEEDS_REVIEW" | "FAILED" | "CANCELLED";

interface Item {
  id: string;
  file_name: string;
  archive_name: null;
  size_bytes: number;
  sha256: string;
  status: Status;
  reason: string | null;
  package_id: null;
}
interface Batch {
  id: string;
  source: "UPLOAD";
  customer_id: string;
  owner_id: string;
  created_by: string;
  created_at: string;
  upload_session_id: null;
  items: Item[];
}

async function sha256(data: ArrayBuffer): Promise<string> {
  const digest = await crypto.subtle.digest("SHA-256", data);
  return [...new Uint8Array(digest)].map((b) => b.toString(16).padStart(2, "0")).join("");
}

function summary(b: Batch) {
  const count = (s: Item["status"]) => b.items.filter((i) => i.status === s).length;
  const [queued, processing] = [count("QUEUED"), count("PROCESSING")];
  const total = b.items.length;
  const { items: _items, upload_session_id: _session, ...rest } = b;
  return {
    ...rest,
    state: queued + processing ? "PROCESSING" : "COMPLETED",
    progress: {
      total,
      queued,
      processing,
      ready: count("READY"),
      duplicate: count("DUPLICATE"),
      needs_review: count("NEEDS_REVIEW"),
      failed: count("FAILED"),
      cancelled: count("CANCELLED"),
      done: total - queued - processing,
    },
  };
}

const full = (b: Batch) => ({ batch: summary(b), upload_session_id: null, items: b.items });

export const importHandlers = (ctx: Ctx) => {
  const batches: Batch[] = [];
  const editor = (db: MockDb, request: Request) => {
    const user = currentUser(db, request);
    requirePermission(user, "EDIT_PACKAGE");
    return user;
  };
  const visible = (db: MockDb, request: Request) => {
    editor(db, request);
    return batches; // the mock has one company
  };
  const find = (db: MockDb, request: Request, batchId: unknown) => {
    const b = visible(db, request).find((x) => x.id === batchId);
    if (!b) throw notFound();
    return b;
  };
  return [
    http.post(
      "*/v1/import-batches",
      route(ctx, async ({ request }, db) => {
        const user = editor(db, request);
        const body = await form(request);
        const files = body.getAll("files").filter((f): f is File => f instanceof Blob);
        if (files.length < 1 || files.length > 20)
          throw new MockError(
            "VALIDATION_ERROR",
            badRequest("Bir sorğuda 1–20 fayl göndərilə bilər."),
            422,
            { max_files: 20 },
          );
        const items: Item[] = [];
        for (const f of files) {
          const name = (f.name || "fayl").split(/[\\/]/).pop()!.slice(0, 255);
          const ok = SUPPORTED.test(name);
          items.push({
            id: crypto.randomUUID(),
            file_name: name,
            archive_name: null,
            size_bytes: f.size,
            sha256: await sha256(await f.arrayBuffer()),
            status: ok ? "QUEUED" : "FAILED",
            reason: ok ? null : /\.zip$/i.test(name) ? "ARCHIVE_NOT_SUPPORTED" : "UNSUPPORTED_TYPE",
            package_id: null,
          });
        }
        const batch: Batch = {
          id: crypto.randomUUID(),
          source: "UPLOAD",
          customer_id: String(body.get("customer_id") ?? ""),
          owner_id: String(body.get("owner_id") ?? ""),
          created_by: id.user(user.id),
          created_at: db.nowIso(),
          upload_session_id: null,
          items,
        };
        batches.unshift(batch);
        return json(full(batch), 201);
      }),
    ),
    http.post(
      "*/v1/upload-sessions/:session_id/import-batches",
      route(ctx, ({ request }, db) => {
        editor(db, request);
        throw new MockError(
          "VALIDATION_ERROR",
          badRequest("Mock rejimində idxal yalnız fayllarla mümkündür."),
          422,
        );
      }),
    ),
    http.get(
      "*/v1/import-batches",
      route(ctx, ({ request }, db) =>
        json({ items: visible(db, request).map(summary), next_cursor: null }),
      ),
    ),
    http.get(
      "*/v1/import-batches/:batch_id",
      route(ctx, ({ request, params }, db) => json(full(find(db, request, params.batch_id)))),
    ),
    // B-40b. shortcut: mock items fail only by refusal (never PROCESSING_ERROR), so a retry
    // changes nothing; cancel turns QUEUED into CANCELLED.
    http.post(
      "*/v1/import-batches/:batch_id/retry-failed",
      route(ctx, ({ request, params }, db) => json(full(find(db, request, params.batch_id)))),
    ),
    http.post(
      "*/v1/import-batches/:batch_id/cancel-unstarted",
      route(ctx, ({ request, params }, db) => {
        const b = find(db, request, params.batch_id);
        for (const i of b.items) if (i.status === "QUEUED") i.status = "CANCELLED";
        return json(full(b));
      }),
    ),
    http.get(
      "*/v1/import-batches/:batch_id/error-report",
      route(ctx, ({ request, params }, db) => {
        const b = find(db, request, params.batch_id);
        const rows = b.items.flatMap((i, position) => {
          const kind = KIND[i.status];
          if (!kind) return [];
          const reason = i.reason;
          const row = { item_id: i.id, position, file_name: i.file_name, archive_name: null };
          const message = tr(MESSAGE[kind]);
          return [
            { ...row, status: i.status, reason, kind, message, attempts: 0, retriable: false },
          ];
        });
        if (new URL(request.url).searchParams.get("format") !== "csv") {
          const kinds = [...new Set(rows.map((r) => r.kind))];
          const by_kind = kinds.map((kind) => ({
            kind,
            count: rows.filter((r) => r.kind === kind).length,
          }));
          return json({
            batch_id: b.id,
            progress: summary(b).progress,
            retriable: 0,
            by_kind,
            items: rows,
          });
        }
        const head =
          "position,file_name,archive_name,status,reason,kind,message,attempts,retriable";
        const cells = rows.map((r) =>
          [r.position, r.file_name, r.archive_name, r.status, r.reason, r.kind, r.message, 0, false]
            .map(safeCell)
            .join(","),
        );
        return new HttpResponse(`\uFEFF${[head, ...cells].join("\r\n")}\r\n`, {
          headers: { "Content-Type": "text/csv; charset=utf-8" },
        });
      }),
    ),
  ];
};

// The mock's FAILED items are refused files (no archive is unpacked, nothing is processed).
const KIND: Partial<Record<Status, "FILE_REFUSED" | "CANCELLED">> = {
  FAILED: "FILE_REFUSED",
  CANCELLED: "CANCELLED",
};
const MESSAGE = {
  FILE_REFUSED: { az: "Fayl qəbul edilmədi.", en: "The file was refused." },
  CANCELLED: { az: "Emal başlamadan ləğv edildi.", en: "Cancelled before processing." },
};
/** Quoted; a leading =, +, -, @, tab or CR gets a ' so a spreadsheet never runs it. */
const safeCell = (v: unknown) => {
  const s = String(v ?? "");
  const t = /^[=+\-@\t\r]/.test(s) ? `'${s}` : s;
  return `"${t.replaceAll('"', '""')}"`;
};
