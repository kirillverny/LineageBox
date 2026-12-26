"""A table someone keeps in a spreadsheet, read as text: an Excel workbook (.xlsx) or a CSV file. Only what is written
in its cells is read: a formula gives the value it had when the workbook was saved.
"""
import csv
import io
import re
import zipfile
from datetime import datetime, timedelta
from pathlib import Path
from xml.etree import ElementTree

from lineagebox import errors

MOST_XML = 200 << 20  # bytes of one part of a workbook, unpacked: more than any list of photos
_M = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
_R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
_DATES = {14, 15, 16, 17, 22}  # Excel's own number formats that show a day


class Problem(errors.Problem):
    """A table that can't be read; the message says why."""


def read(path: Path, sheet: str = "", header: int = 1) -> tuple[list[str], list[tuple[int, dict[str, str]]]]:
    """The table's columns, and its rows below them, each as (its number in the file, {column: text}). Empty rows are
    left out, and so are columns without a name; of two columns with one name, the first counts. sheet: a workbook's
    sheet by name, else its first."""
    rows = _csv(path) if path.suffix.lower() in (".csv", ".tsv", ".txt") else _xlsx(path, sheet)
    names: dict[int, str] = {}
    out = []
    for number, cells in rows:
        if number < header:
            continue
        if number == header:
            for i, text in sorted(cells.items()):
                if (name := " ".join(text.split())) and name not in names.values():
                    names[i] = name
        elif row := {name: cells[i].strip() for i, name in names.items() if cells.get(i, "").strip()}:
            out.append((number, row))
    if not names:
        raise Problem(f"Row {header} of {path.name} is empty: it should name the columns.")
    return list(names.values()), out


def _csv(path: Path):
    try:
        text = path.read_bytes().decode("utf-8-sig")
    except UnicodeDecodeError:
        raise Problem(f"{path.name} isn't UTF-8 text: save it again as CSV UTF-8, or as .xlsx.") from None
    first = text.partition("\n")[0]
    delimiter = max(",;\t", key=first.count)  # Excel writes ; where a comma is the decimal sign
    for number, row in enumerate(csv.reader(io.StringIO(text, newline=""), delimiter=delimiter), 1):
        yield number, dict(enumerate(row))


def _xlsx(path: Path, sheet: str):
    try:
        z = zipfile.ZipFile(path)
    except zipfile.BadZipFile:
        raise Problem(f"{path.name} isn't an Excel workbook (.xlsx) or a CSV file.") from None
    with z:
        book = _part(z, "xl/workbook.xml")
        links = _part(z, "xl/_rels/workbook.xml.rels")
        if book is None or links is None:
            raise Problem(f"{path.name} isn't an Excel workbook (.xlsx) or a CSV file.")
        sheets = {s.get("name"): s.get(_R + "id") for s in book.iter(_M + "sheet")}
        if sheet and sheet not in sheets:
            raise Problem(f"{path.name} has no sheet {sheet!r}. It has: {', '.join(sheets)}.")
        wanted = sheets[sheet] if sheet else next(iter(sheets.values()), None)
        target = next((r.get("Target") for r in links if r.get("Id") == wanted), "")
        root = _part(z, target.lstrip("/") if target.startswith("/") else f"xl/{target}")
        if root is None:
            raise Problem(f"{path.name} is damaged: a sheet is missing from it.")
        strings = _part(z, "xl/sharedStrings.xml")
        shared = [_words(si) for si in strings.findall(_M + "si")] if strings is not None else []
        dated = _date_styles(_part(z, "xl/styles.xml"))
        settings = book.find(_M + "workbookPr")
        since_1904 = settings is not None and settings.get("date1904") in ("1", "true")
        number = 0
        for row in root.iter(_M + "row"):
            number = int(row.get("r") or number + 1)
            cells, at = {}, -1
            for c in row.findall(_M + "c"):
                at = _column(c.get("r")) if c.get("r") else at + 1
                cells[at] = _value(c, shared, dated, since_1904)
            yield number, cells


def _part(z: zipfile.ZipFile, name: str):
    try:
        info = z.getinfo(name)
    except KeyError:
        return None
    if info.file_size > MOST_XML:
        raise Problem(f"The workbook is too big: {name} is over {MOST_XML >> 20} MB.")
    try:
        data = z.read(info)
        if b"<!DOCTYPE" in data[:2000]:  # no workbook has one: entities that unpack to gigabytes need it
            raise Problem(f"The workbook is damaged: {name} can't be read.")
        return ElementTree.fromstring(data)
    except (ElementTree.ParseError, zipfile.BadZipFile, RuntimeError):  # RuntimeError: locked with a password
        raise Problem(f"The workbook is damaged or locked: {name} can't be read.") from None


def _words(el) -> str:
    """The text of a shared or inline string, whole or in pieces of different looks; not how it is read aloud (rPh,
    over Japanese)."""
    return "".join([el.findtext(_M + "t") or "", *(r.findtext(_M + "t") or "" for r in el.findall(_M + "r"))])


def _date_styles(styles) -> set[int]:
    """The cell styles that show a number as a day."""
    if styles is None:
        return set()
    own = {int(f.get("numFmtId")): f.get("formatCode") or "" for f in styles.iter(_M + "numFmt")}
    said = re.compile(r'"[^"]*"|\[[^\]]*\]|\\.')  # words shown as they are, colors and languages
    days = _DATES | {k for k, code in own.items() if re.search("[dy]", said.sub("", code), re.IGNORECASE)}
    looks = styles.find(_M + "cellXfs")
    return {i for i, xf in enumerate(looks if looks is not None else ()) if int(xf.get("numFmtId") or 0) in days}


def _column(ref: str) -> int:
    n = 0
    for ch in ref.rstrip("0123456789"):
        n = n * 26 + ord(ch) - 64
    return n - 1


def _value(c, shared: list[str], dated: set[int], since_1904: bool) -> str:
    kind, value = c.get("t"), c.findtext(_M + "v")
    if kind == "inlineStr":
        inline = c.find(_M + "is")
        return _words(inline) if inline is not None else ""
    if value is None or kind == "e":  # an error, like #N/A
        return ""
    if kind == "s":
        return shared[int(value)]
    if kind in ("str", "b"):
        return value
    if kind == "d":
        return value[:10]
    n = float(value)
    if int(c.get("s") or 0) in dated and n >= 1:
        # Excel counts from 1900 and thinks that year had a February 29
        start = datetime(1904, 1, 1) if since_1904 else datetime(1899, 12, 31) if n < 60 else datetime(1899, 12, 30)
        return (start + timedelta(days=int(n))).date().isoformat()
    return str(int(n)) if n.is_integer() else repr(n)
