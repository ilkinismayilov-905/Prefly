"""ZIP expansion for bulk import (B-40a). An archive is trusted as a whole or refused as a whole
with one reason — never partly. The central directory is checked first (names, links,
encryption, nesting, counts, sizes, ratios); the entries are then read in memory with the same
limits, because declared sizes can lie (zipfile also stops at the declared size and checks the
CRC). A time budget bounds the work. Nothing is written to disk: an entry name only becomes a
sanitized base name, a label, never a path. Nested archives are refused, not unpacked. Each
entry then goes through the ordinary intake scan (quarantine rules apply)."""

import io
import re
import stat
import time
import unicodedata
import zipfile
import zlib
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import PurePosixPath

from payproof.domain.import_batch import ArchiveLimits, ItemReason
from payproof.services.upload import clean_name

__all__ = ["Entry", "Expanded", "expand", "is_archive"]

CHUNK = 64 * 1024
_DRIVE = re.compile(r"^[A-Za-z]:")
_NESTED_SUFFIXES = {".zip", ".7z", ".rar", ".gz", ".tgz", ".tar", ".bz2", ".xz", ".jar", ".cab"}
_NESTED_MAGIC: tuple[bytes, ...] = (b"PK\x03\x04", b"PK\x05\x06", b"\x1f\x8b", b"Rar!")
_NESTED_MAGIC += (b"7z\xbc\xaf\x27\x1c", b"BZh", b"\xfd7zXZ\x00", b"MSCF")
_OOXML = {".xlsx"}  # a ZIP container by design; the intake scan checks it
_METHODS = {zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED}


@dataclass(frozen=True)
class Entry:
    name: str  # sanitized base name
    data: bytes


@dataclass(frozen=True)
class Expanded:
    entries: tuple[Entry, ...]
    reason: ItemReason | None  # set: the whole archive is refused and `entries` is empty


class _Refused(Exception):
    def __init__(self, reason: ItemReason) -> None:
        self.reason = reason


def is_archive(file_name: str) -> bool:
    return PurePosixPath(file_name.lower()).suffix == ".zip"


def _unsafe_path(raw: str) -> bool:
    if not raw or "\0" in raw or raw.startswith(("/", "\\")) or _DRIVE.match(raw):
        return True
    return any(part == ".." for part in re.split(r"[\\/]", raw))


def _check_entry(info: zipfile.ZipInfo, limits: ArchiveLimits) -> None:
    if _unsafe_path(info.orig_filename):  # before zipfile cut it at a NUL byte
        raise _Refused(ItemReason.PATH_TRAVERSAL)
    kind = stat.S_IFMT(info.external_attr >> 16)  # 0: no type recorded (e.g. 0o600)
    if info.create_system == 3 and kind not in (0, stat.S_IFREG, stat.S_IFDIR):
        raise _Refused(ItemReason.SYMLINK)  # also devices and pipes
    if info.is_dir():
        return
    if info.flag_bits & 0x1:
        raise _Refused(ItemReason.ENCRYPTED_ENTRY)
    if PurePosixPath(info.filename.lower()).suffix in _NESTED_SUFFIXES:
        raise _Refused(ItemReason.NESTED_ARCHIVE)
    if info.compress_type not in _METHODS:
        raise _Refused(ItemReason.ARCHIVE_CORRUPT)
    if info.file_size > limits.max_entry_bytes:
        raise _Refused(ItemReason.ENTRY_TOO_LARGE)
    _ratio(info.file_size, info.compress_size, limits)


def _ratio(unpacked: int, packed: int, limits: ArchiveLimits) -> None:
    if unpacked > limits.ratio_floor and unpacked > limits.max_ratio * max(packed, 1):
        raise _Refused(ItemReason.COMPRESSION_RATIO)


def _key(name: str) -> str:
    return unicodedata.normalize("NFC", name).casefold()


def _files(z: zipfile.ZipFile, limits: ArchiveLimits) -> list[tuple[zipfile.ZipInfo, str]]:
    infos = z.infolist()
    files = [i for i in infos if not i.is_dir()]
    if len(files) > limits.max_entries:
        raise _Refused(ItemReason.TOO_MANY_FILES)
    for info in infos:
        _check_entry(info, limits)
    if not files:
        raise _Refused(ItemReason.EMPTY_ARCHIVE)
    if sum(i.file_size for i in files) > limits.max_total_bytes:
        raise _Refused(ItemReason.TOTAL_TOO_LARGE)
    named = [(i, clean_name(i.filename)) for i in files]
    if len({_key(n) for _, n in named}) != len(named):
        raise _Refused(ItemReason.DUPLICATE_NAME)
    return named


def _read(
    z: zipfile.ZipFile, info: zipfile.ZipInfo, limits: ArchiveLimits, budget: Callable[[], None]
) -> bytes:
    out = bytearray()
    with z.open(info) as f:
        while chunk := f.read(CHUNK):
            budget()
            out += chunk
            if len(out) > limits.max_entry_bytes:
                raise _Refused(ItemReason.ENTRY_TOO_LARGE)
            _ratio(len(out), info.compress_size, limits)
    suffix = PurePosixPath(info.filename.lower()).suffix
    if out.startswith(_NESTED_MAGIC) and suffix not in _OOXML:
        raise _Refused(ItemReason.NESTED_ARCHIVE)
    return bytes(out)


def expand(
    data: bytes, limits: ArchiveLimits | None = None, clock: Callable[[], float] = time.monotonic
) -> Expanded:
    """CPU work: call it in a thread. Never raises for a hostile archive."""
    limits = limits or ArchiveLimits()
    deadline = clock() + limits.time_budget_s

    def budget() -> None:
        if clock() > deadline:
            raise _Refused(ItemReason.TIME_BUDGET)

    try:
        if len(data) > limits.max_archive_bytes:
            raise _Refused(ItemReason.ARCHIVE_TOO_LARGE)
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            named = _files(z, limits)
            entries, total = [], 0
            for info, name in named:
                budget()
                body = _read(z, info, limits, budget)
                total += len(body)
                if total > limits.max_total_bytes:
                    raise _Refused(ItemReason.TOTAL_TOO_LARGE)
                entries.append(Entry(name, body))
    except _Refused as refused:
        return Expanded((), refused.reason)
    except RuntimeError:  # zipfile: a password is required
        return Expanded((), ItemReason.ENCRYPTED_ENTRY)
    except (zipfile.BadZipFile, zlib.error, EOFError, NotImplementedError, ValueError, OSError):
        return Expanded((), ItemReason.ARCHIVE_CORRUPT)
    return Expanded(tuple(entries), None)
