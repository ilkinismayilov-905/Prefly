"""ZIP expansion (B-40a) with generated hostile archives: an unsafe archive is refused as a
whole with one reason; nothing is ever written to a path taken from the archive."""

import io
import itertools
import warnings
import zipfile

import pytest

from payproof.domain.import_batch import ArchiveLimits, ItemReason
from payproof.services.intake_archive import expand, is_archive

PDF = b"%PDF-1.4\n" + b"x" * 64


def make_zip(*entries: tuple[str | zipfile.ZipInfo, bytes], deflate: bool = True) -> bytes:
    buf = io.BytesIO()
    method = zipfile.ZIP_DEFLATED if deflate else zipfile.ZIP_STORED
    with zipfile.ZipFile(buf, "w", method) as z:
        for name, data in entries:
            z.writestr(name, data)
    return buf.getvalue()


def _reason(data: bytes, limits: ArchiveLimits | None = None) -> ItemReason | None:
    return expand(data, limits or ArchiveLimits()).reason


def test_a_safe_archive_yields_its_files_by_base_name() -> None:
    out = expand(make_zip(("inv-1.pdf", PDF), ("dir/", b""), ("dir/sub/inv-2.pdf", PDF + b"2")))
    assert out.reason is None
    assert [(e.name, e.data) for e in out.entries] == [
        ("inv-1.pdf", PDF),
        ("inv-2.pdf", PDF + b"2"),
    ]


@pytest.mark.parametrize(
    "name",
    ["../evil.pdf", "a/../../evil.pdf", "/etc/evil.pdf", "\\evil.pdf", "..\\evil.pdf",
     "a\\..\\..\\evil.pdf", "C:\\evil.pdf", "c:/evil.pdf"],
)  # fmt: skip
def test_path_traversal_refuses_the_whole_archive(name: str) -> None:
    data = make_zip(("ok.pdf", PDF), (name, PDF))
    out = expand(data)
    assert (out.reason, out.entries) == (ItemReason.PATH_TRAVERSAL, ())


def test_a_nul_byte_in_a_name_is_refused() -> None:
    # zipfile cannot write it: patch the name in both headers ("inv.pdf_.exe" → "inv.pdf\0.exe")
    data = make_zip(("ok.pdf", PDF), ("inv.pdf_.exe", PDF)).replace(
        b"inv.pdf_.exe", b"inv.pdf\0.exe"
    )
    assert _reason(data) == ItemReason.PATH_TRAVERSAL


def test_a_symlink_refuses_the_archive() -> None:
    link = zipfile.ZipInfo("link.pdf")
    link.create_system = 3  # unix
    link.external_attr = 0o120777 << 16
    assert _reason(make_zip(("ok.pdf", PDF), (link, b"/etc/passwd"))) == ItemReason.SYMLINK


def test_an_encrypted_entry_refuses_the_archive() -> None:
    data = bytearray(make_zip(("ok.pdf", PDF), ("secret.pdf", PDF)))
    # set the "encrypted" flag in the local header and the central directory of every entry
    for sig, offset in ((b"PK\x03\x04", 6), (b"PK\x01\x02", 8)):
        start = 0
        while (at := data.find(sig, start)) >= 0:
            data[at + offset] |= 0x01
            start = at + 4
    assert _reason(bytes(data)) == ItemReason.ENCRYPTED_ENTRY


@pytest.mark.parametrize(
    ("name", "data"),
    [("inner.zip", make_zip(("a.pdf", PDF))), ("inner.pdf", make_zip(("a.pdf", PDF))),
     ("x.tar.gz", b"\x1f\x8b\x08\x00" + b"\0" * 20), ("x.7z", b"7z\xbc\xaf\x27\x1c" + b"\0" * 8),
     ("x.rar", b"Rar!\x1a\x07\x00")],
)  # fmt: skip
def test_a_nested_archive_is_refused_not_unpacked(name: str, data: bytes) -> None:
    assert _reason(make_zip(("ok.pdf", PDF), (name, data))) == ItemReason.NESTED_ARCHIVE


def test_an_xlsx_entry_is_not_an_archive() -> None:
    xlsx = make_zip(("[Content_Types].xml", b"<Types/>"))
    out = expand(make_zip(("rows.xlsx", xlsx)))
    assert out.reason is None and out.entries[0].name == "rows.xlsx"


def test_too_many_files() -> None:
    data = make_zip(*((f"inv-{i}.pdf", PDF) for i in range(4)))
    assert _reason(data, ArchiveLimits(max_entries=3)) == ItemReason.TOO_MANY_FILES
    assert _reason(data, ArchiveLimits(max_entries=4)) is None


def test_total_unpacked_size() -> None:
    data = make_zip(*((f"inv-{i}.pdf", PDF + bytes(1000)) for i in range(3)), deflate=False)
    assert _reason(data, ArchiveLimits(max_total_bytes=2500)) == ItemReason.TOTAL_TOO_LARGE


def test_per_file_size() -> None:
    data = make_zip(("big.pdf", PDF + bytes(5000)), deflate=False)
    assert _reason(data, ArchiveLimits(max_entry_bytes=4000)) == ItemReason.ENTRY_TOO_LARGE


def test_a_zip_bomb_is_refused_by_its_compression_ratio() -> None:
    bomb = make_zip(("bomb.pdf", PDF + bytes(4 * 1024 * 1024)))
    assert len(bomb) < 64 * 1024
    assert _reason(bomb, ArchiveLimits(ratio_floor=1024 * 1024)) == ItemReason.COMPRESSION_RATIO


def test_the_size_in_the_directory_cannot_lie() -> None:
    honest = make_zip(("inv.pdf", PDF + bytes(5000)), deflate=False)
    data = bytearray(honest)
    central = data.find(b"PK\x01\x02")
    data[central + 24 : central + 28] = (10).to_bytes(4, "little")  # claims 10 bytes unpacked
    assert _reason(bytes(data)) == ItemReason.ARCHIVE_CORRUPT


def test_the_time_budget_stops_a_slow_expansion() -> None:
    data = make_zip(*((f"inv-{i}.pdf", PDF) for i in range(5)))
    ticks = itertools.count(0, 4)  # every look at the clock is 4 s later
    out = expand(data, ArchiveLimits(time_budget_s=10), clock=lambda: float(next(ticks)))
    assert (out.reason, out.entries) == (ItemReason.TIME_BUDGET, ())


@pytest.mark.parametrize(
    "names", [("inv.pdf", "inv.pdf"), ("a/inv.pdf", "b/INV.pdf"), ("x/inv.pdf", "inv.pdf")]
)
def test_duplicate_names_are_refused(names: tuple[str, str]) -> None:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")  # zipfile warns about a duplicate name
        data = make_zip((names[0], PDF), (names[1], PDF + b"2"))
    assert _reason(data) == ItemReason.DUPLICATE_NAME


def test_broken_empty_or_oversized_archives() -> None:
    assert _reason(b"PK\x03\x04 not a zip") == ItemReason.ARCHIVE_CORRUPT
    assert _reason(make_zip(("dir/", b""))) == ItemReason.EMPTY_ARCHIVE
    data = make_zip(("inv.pdf", PDF))
    assert _reason(data, ArchiveLimits(max_archive_bytes=len(data) - 1)) == (
        ItemReason.ARCHIVE_TOO_LARGE
    )


def test_only_a_zip_name_is_an_archive() -> None:
    assert is_archive("batch.ZIP") and not is_archive("rows.xlsx") and not is_archive("a.pdf")
