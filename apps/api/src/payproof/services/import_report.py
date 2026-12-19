"""Error report of an import batch (B-40b), a read model: every item that did not become a
package — DUPLICATE, NEEDS_REVIEW, FAILED, CANCELLED — with its code, a message in the request
language, attempts and whether a retry would queue it again; counts per kind. Metadata only:
never document text or a storage link. The CSV has the same rows; every cell is quoted and can
never start a formula (file names come from the client). Tenant-bound via `import_reads.get`."""

import datetime as dt
import uuid
from collections import Counter
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from payproof.core.i18n import Msg, tr
from payproof.domain.format import csv_cell
from payproof.domain.import_batch import PROBLEMS, can_retry, expired, problem_kind
from payproof.services import import_reads

MESSAGES = {
    "ARCHIVE_REFUSED": Msg(
        "Arxiv təhlükəsizlik yoxlamasından keçmədi — heç bir faylı qəbul edilmədi.",
        "The archive failed the safety check — none of its files were accepted.",
    ),
    "FILE_REFUSED": Msg(
        "Fayl təhlükəsizlik yoxlamasından keçmədi və saxlanmadı.",
        "The file failed the safety check and was not stored.",
    ),
    "DUPLICATE": Msg(
        "Bu faktura artıq paketdədir — yeni paket yaradılmadı.",
        "This invoice is already in a package — no new package was created.",
    ),
    "NOT_AN_INVOICE": Msg(
        "Faktura kimi tanınmadı — baxış tələb edir.",
        "Not recognised as an invoice — needs review.",
    ),
    "PROCESSING_ERROR": Msg("Texniki xəta baş verdi.", "A technical error occurred."),
    "CANCELLED": Msg("Emal başlamadan ləğv edildi.", "Cancelled before processing."),
}
CSV_HEADER = (
    "position", "file_name", "archive_name", "status", "reason", "kind", "message", "attempts",
    "retriable",
)  # fmt: skip


async def report(session: AsyncSession, batch_id: uuid.UUID) -> dict[str, Any]:
    """ImportErrorReport (openapi)."""
    batch, items, progress = await import_reads.get(session, batch_id)
    live = not expired(batch.created_at, dt.datetime.now(dt.UTC))
    rows = []
    for i in items:
        if i.status not in PROBLEMS:
            continue
        kind = problem_kind(i.status, i.reason)
        retriable = live and can_retry(i.status, i.reason, i.attempts, stored=bool(i.storage_key))
        rows.append({
            "item_id": i.id, "position": i.position, "file_name": i.file_name,
            "archive_name": i.archive_name, "status": i.status, "reason": i.reason, "kind": kind,
            "message": tr(MESSAGES[kind]), "attempts": i.attempts, "retriable": retriable,
        })  # fmt: skip
    kinds = Counter(r["kind"] for r in rows)
    return {
        "batch_id": batch.id, "progress": progress,
        "retriable": sum(1 for r in rows if r["retriable"]),
        "by_kind": [{"kind": k, "count": n} for k, n in sorted(kinds.items())], "items": rows,
    }  # fmt: skip


def as_csv(body: dict[str, Any]) -> str:
    """UTF-8 BOM + CRLF + every cell quoted, as the audit CSV, so Excel reads it correctly."""
    lines = [",".join(CSV_HEADER)]
    for r in body["items"]:
        cells = [str(r[c]).lower() if c == "retriable" else r[c] for c in CSV_HEADER]
        lines.append(",".join(csv_cell(c) for c in cells))
    return "\ufeff" + "\r\n".join(lines) + "\r\n"
