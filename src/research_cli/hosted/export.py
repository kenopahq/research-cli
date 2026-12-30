"""Build a single data-only worksheet from prefiltered public TGStat hits."""

import re
from collections.abc import Iterable
from io import BytesIO
from xml.sax.saxutils import escape
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from research_cli.providers.tgstat import MAX_POSTS, public_username


_MAX_XML = 25 * 1024 * 1024
_COLUMNS = (
    ("published", "Published", 22), ("title", "Channel", 36), ("username", "Username", 34),
    ("url", "URL", 58), ("text", "Text", 80), ("views", "Views", 16),
    ("quotes", "Quotes", 12), ("shares", "Shares", 12),
)
_INVALID_XML = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]")


def _check_post(hit: dict) -> None:
    if not isinstance(hit, dict) or not isinstance(hit.get("telegram"), dict):
        raise ValueError("expected a TGStat post")
    telegram = hit["telegram"]
    username, message_id = hit.get("username"), hit.get("message_id")
    if not public_username(username) or type(message_id) is not int or not 0 < message_id < 2**31:
        raise ValueError("invalid public post identity")
    url = f"https://t.me/{username}/{message_id}"
    target_id = telegram.get("message_id", message_id)
    if not (hit.get("url") == hit.get("link") == telegram.get("target") == url
            and telegram.get("username", username) == username
            and type(target_id) is int and target_id == message_id
            and telegram.get("private") is False):
        raise ValueError("expected a canonical public post")
    for record in (hit, telegram):
        if ("invite" in record or record.get("public", True) is not True
                or any(record.get(k, False) is not False for k in ("private", "deleted", "internal"))
                or any(record.get(k, url) != url for k in ("url", "link", "target"))):
            raise ValueError("ambiguous post visibility or target")


def _text(value: str) -> str:
    if (not isinstance(value, str) or len(value) > 32767 or value.count("\n") > 253
            or _INVALID_XML.search(value) or len(value.encode("utf-16-le")) > 2 * 32767):
        raise ValueError("invalid or oversized workbook text")
    # Quote literal SpreadsheetML escapes, then preserve CR through XML newline normalization.
    value = re.sub(r"_(?=x[0-9a-fA-F]{4}_)", "_x005F_", value)
    return escape(value, {"\r": "&#13;"})


def _row(number: int, hit: dict | None = None) -> str:
    cells = []
    for column, (key, heading, _) in enumerate(_COLUMNS):
        if hit is not None and key not in hit:
            continue
        ref = f"{chr(65 + column)}{number}"
        value = heading if hit is None else hit[key]
        if hit is not None and key in ("views", "quotes", "shares"):
            if type(value) is not int or not 0 <= value < 10**15:  # Excel has 15 digits of precision.
                raise ValueError("invalid workbook count")
            cells.append(f'<c r="{ref}" t="n"><v>{value}</v></c>')
        else:
            cells.append(f'<c r="{ref}" t="inlineStr"><is><t xml:space="preserve">{_text(value)}</t></is></c>')
    return f'<row r="{number}">{"".join(cells)}</row>'


_MAIN = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
_DOC = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
_PACKAGE = "http://schemas.openxmlformats.org/package/2006"
_MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml"


def _relationship(kind: str, target: str) -> str:
    return (f'<Relationships xmlns="{_PACKAGE}/relationships">'
            f'<Relationship Id="rId1" Type="{_DOC}/{kind}" Target="{target}"/></Relationships>')


_PARTS = {
    "[Content_Types].xml": (
        f'<Types xmlns="{_PACKAGE}/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        f'<Override PartName="/xl/workbook.xml" ContentType="{_MIME}.sheet.main+xml"/>'
        f'<Override PartName="/xl/worksheets/sheet1.xml" ContentType="{_MIME}.worksheet+xml"/></Types>'
    ),
    "_rels/.rels": _relationship("officeDocument", "xl/workbook.xml"),
    "xl/workbook.xml": (
        f'<workbook xmlns="{_MAIN}" xmlns:r="{_DOC}"><sheets>'
        '<sheet name="Public posts" sheetId="1" r:id="rId1"/></sheets></workbook>'
    ),
    "xl/_rels/workbook.xml.rels": _relationship("worksheet", "worksheets/sheet1.xml"),
}


def _sheet(hits: list[dict]) -> Iterable[str]:
    columns = "".join(
        f'<col min="{i}" max="{i}" width="{width}" customWidth="1"/>'
        for i, (_, _, width) in enumerate(_COLUMNS, 1)
    )
    yield f'<worksheet xmlns="{_MAIN}"><cols>{columns}</cols><sheetData>'
    yield _row(1)
    for number, hit in enumerate(hits, 2):
        _check_post(hit)
        yield _row(number, hit)
    yield "</sheetData></worksheet>"


def public_workbook(hits: list[dict]) -> bytes:
    """Return XLSX bytes or raise ValueError for the entire batch; the caller checks source visibility."""
    if not isinstance(hits, list) or len(hits) > MAX_POSTS:
        raise ValueError(f"expected at most {MAX_POSTS} public posts")
    parts: dict[str, Iterable[str]] = {path: (xml,) for path, xml in _PARTS.items()}
    parts["xl/worksheets/sheet1.xml"] = _sheet(hits)
    output = BytesIO()
    remaining = _MAX_XML
    with ZipFile(output, "w") as archive:
        for path, chunks in parts.items():
            info = ZipInfo(path, date_time=(1980, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.compress_type = ZIP_DEFLATED
            with archive.open(info, "w") as part:
                for chunk in chunks:
                    data = chunk.encode("utf-8")
                    remaining -= len(data)
                    if remaining < 0:
                        raise ValueError("workbook XML exceeds 25 MiB")
                    part.write(data)
    return output.getvalue()
