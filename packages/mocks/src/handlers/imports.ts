// Bulk import (B-40a): batches of the caller's company.
// shortcut: the mock has no worker and does not unpack archives — a supported file stays QUEUED
// (the batch stays PROCESSING), a ZIP is FAILED with ARCHIVE_NOT_SUPPORTED, anything else
// UNSUPPORTED_TYPE; no package is created. The real API expands ZIPs under strict limits,
// scans every file and processes the items in the background (W-40 builds on the real API).
import { http } from "msw";
import { MockError } from "../domain/audit";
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
      route(ctx, ({ request, params }, db) => {
        const b = visible(db, request).find((x) => x.id === params.batch_id);
        if (!b) throw notFound();
        return json(full(b));
      }),
    ),
  ];
};
