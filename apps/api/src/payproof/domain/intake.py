"""Smart Upload intake states (B-39a); the scan itself is `services.intake_scan`.

CLEAN       a supported, intact document — the only state that is stored and offered on
QUARANTINED dangerous (executable, macro, script, embedded file, encrypted, corrupt): never
            stored, never classified or previewed
REJECTED    not a supported document (unknown type, ZIP, too large, wrong extension …)
PENDING_SCAN reserved for an asynchronous scanner; files are scanned synchronously today"""

import datetime as dt
from enum import StrEnum

SESSION_TTL = dt.timedelta(hours=24)
MAX_FILES = 50  # per session
MAX_FILES_PER_REQUEST = 20


class ScanStatus(StrEnum):
    PENDING_SCAN = "PENDING_SCAN"
    CLEAN = "CLEAN"
    QUARANTINED = "QUARANTINED"
    REJECTED = "REJECTED"


class ScanReason(StrEnum):
    # quarantine
    CORRUPT = "CORRUPT"
    ENCRYPTED = "ENCRYPTED"
    ACTIVE_CONTENT = "ACTIVE_CONTENT"
    EMBEDDED_FILE = "EMBEDDED_FILE"
    EXECUTABLE = "EXECUTABLE"
    COMPRESSION_BOMB = "COMPRESSION_BOMB"
    # reject
    EMPTY_FILE = "EMPTY_FILE"
    FILE_TOO_LARGE = "FILE_TOO_LARGE"
    TOO_MANY_PAGES = "TOO_MANY_PAGES"
    UNSUPPORTED_TYPE = "UNSUPPORTED_TYPE"
    ARCHIVE_NOT_SUPPORTED = "ARCHIVE_NOT_SUPPORTED"  # ZIP is unpacked by B-40, not here
    EXTENSION_MISMATCH = "EXTENSION_MISMATCH"
    MIME_MISMATCH = "MIME_MISMATCH"


QUARANTINE = frozenset(
    {
        ScanReason.CORRUPT,
        ScanReason.ENCRYPTED,
        ScanReason.ACTIVE_CONTENT,
        ScanReason.EMBEDDED_FILE,
        ScanReason.EXECUTABLE,
        ScanReason.COMPRESSION_BOMB,
    }
)


def status_for(reason: ScanReason) -> ScanStatus:
    return ScanStatus.QUARANTINED if reason in QUARANTINE else ScanStatus.REJECTED
