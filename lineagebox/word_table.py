"""What a family wrote about its photos in a table of its own (an Excel list of the scans, a CSV from another archive),
brought in: `lineagebox table`. One row is one photo; a caption, its words in other languages, tags, a date and a place
come in as if someone had typed them on the photo's page.

Which column is which is said in a small TOML file (Columns), since every family's table has its own. Each entry is a
template: "{Description}" is that column, and "{Description}\\n{Who}" two of them, one under the other. A line whose
columns are all empty is left out. A date in words of another language ("около 1932") is said as the date box takes it
by the file's own patterns.

look() only reads: it says for each row which photo it is and what would change, and that is what the command prints.
save() does it, as one change that Recent changes can undo. The table goes before what the photo's file says: a caption
brought in from it (imports.py), its date and its GPS give way. Words, dates and places a person already gave a photo
here stay, unless they are to be replaced; the table's row then says so.
"""
import csv
import json
import re
import sqlite3
import tomllib
import unicodedata
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

from lineagebox import access, catalog, changes, comments, dates, errors, events, i18n, places, sheets, tagging, wording

FIELDS = ("file", "number", "caption", "tags", "date", "precision", "spot", "place")
SAID = ("caption", "place")  # those that can be said in other languages too: "caption:ru"
PRECISIONS = ("day", "month", "year", "decade", "unknown")
_COLUMN = re.compile(r"\{([^{}]+)\}")


class Problem(errors.Problem):
    """A table, or what is said of its columns, that can't be used."""


@dataclass
class Columns:
    """What the columns file says (docs/command-line.md, A table of your own). Without one, columns named as the
    fields are ("file", "caption", "caption:ru"...) are taken."""
    templates: dict[str, list[str]]       # field, or "caption:ru", "place:ru" -> its templates (tags, files: several)
    precision: dict[str, str]             # the table's word for how exactly a date is known -> one of PRECISIONS
    dates: list[tuple[re.Pattern, str]] = field(default_factory=list)  # found in a date -> what the date box takes
    sheet: str = ""
    header: int = 1
    any: bool = False                     # no file said them: a table may lack some

    @classmethod
    def read(cls, path: Path | None) -> "Columns":
        if path is None:
            return cls({f: ["{%s}" % f] for f in (*FIELDS, *(f"{f}:{lang}" for f in SAID
                                                                    for lang in i18n.installed()))},
                       {p: p for p in PRECISIONS}, any=True)
        try:
            said = tomllib.loads(path.read_text(encoding="utf-8-sig"))
        except (tomllib.TOMLDecodeError, UnicodeDecodeError) as e:
            raise Problem(f"{path.name} can't be read: {e}") from None
        columns = said.get("columns", {})
        for name in columns:
            base, _, lang = name.partition(":")
            if base not in FIELDS or (lang and base not in SAID):
                raise Problem(f"{path.name}: there is no field {name!r}. There are: {', '.join(FIELDS)}, and "
                              "caption:ru and place:ru for a caption and a place in another language.")
            if lang and lang not in i18n.installed():
                raise Problem(f"{path.name}: {name!r} is in a language this LineageBox doesn't have. It has: "
                              f"{', '.join(i18n.installed())}.")
        if not {"file", "number"} & set(columns):
            raise Problem(f"{path.name} doesn't say which column has the photo's file name (file) or number (number).")
        precision = {}
        for known, words in said.get("precision", {}).items():
            if known not in PRECISIONS:
                raise Problem(f"{path.name}: a date is known to the {', '.join(PRECISIONS)}, not {known!r}.")
            for word in [words] if isinstance(words, str) else words:
                precision[word.casefold()] = known
        try:
            patterns = [(re.compile(found, re.IGNORECASE), date) for found, date in said.get("dates", {}).items()]
        except re.error as e:
            raise Problem(f"{path.name}: a pattern of [dates] can't be used: {e}") from None
        return cls({k: [v] if isinstance(v, str) else list(v) for k, v in columns.items()},
                   precision or {p: p for p in PRECISIONS}, patterns, said.get("sheet", ""), said.get("header", 1))

    def check(self, names: list[str], where: str) -> None:
        """A misspelled column would silently leave its words out of every photo."""
        if self.any:
            if not {"file", "number"} & set(names):
                raise Problem(f"{where} has no column named file or number: say which one has the photo's file name in "
                              "a columns file.")
            return
        wanted = {c for templates in self.templates.values() for t in templates for c in _COLUMN.findall(t)}
        if missing := sorted(wanted - set(names)):
            raise Problem(f"{where} has no column {', '.join(map(repr, missing))}. It has: {', '.join(names)}.")

    def all(self, name: str, row: dict[str, str]) -> list[str]:
        return [text for t in self.templates.get(name, ()) if (text := _filled(t, row))]

    def one(self, name: str, row: dict[str, str]) -> str:
        return "\n".join(self.all(name, row))


def _plain(text: str) -> str:
    """Without what is in brackets."""
    return " ".join(re.sub(r"\([^()]*\)", " ", text).split())


def _filled(template: str, row: dict[str, str]) -> str:
    lines = []
    for line in template.split("\n"):
        named = _COLUMN.findall(line)
        if not named or any(row.get(c) for c in named):
            lines.append(_COLUMN.sub(lambda m: row.get(m[1], ""), line))
    return "\n".join(lines).strip() if any(row.get(c) for c in _COLUMN.findall(template)) else ""


@dataclass
class Row:
    """One row of the table, and what it does to its photo."""
    number: int                            # in the file, as the spreadsheet counts
    called: str                            # what it calls its photo: a file name or a number
    image_id: int | None = None
    path: str = ""
    caption: str | None = None
    said: dict[str, str] = field(default_factory=dict)   # {"text:ru": ...}, as wording.save takes them
    tags: list[str] = field(default_factory=list)
    date: str | None = None                # as tagging.set_date takes it; "" for a date that is not known
    place: tuple[float, float, str] | None = None
    place_name: str = ""                   # what said_place is of: the table's name for the place
    said_place: dict[str, str] = field(default_factory=dict)  # {"name:ru": ...}
    kept: list[str] = field(default_factory=list)        # what someone wrote here already, that the table has otherwise
    problems: list[str] = field(default_factory=list)

    @property
    def changes(self) -> list[str]:
        """What of the photo changes, in a word each."""
        return [name for name, there in (("caption", self.caption is not None),
                                         ("other languages", self.said or self.said_place), ("tags", self.tags),
                                         ("date", self.date is not None), ("place", self.place))
                if there]


# ---- which photo ----------------------------------------------------------------------------------------------------

def _name(text: str) -> str:
    """A file's name as it is compared: without its folders, whatever the case, and a letter with its accent as one."""
    return unicodedata.normalize("NFC", re.split(r"[/\\]", text.strip())[-1]).casefold()


def _bare(text: str) -> str:
    """A number as it is compared: FA-0005 and FA-00005 are one."""
    return re.sub(r"(?<!\d)0+(?=\d)", "", _name(text))


class _Photos:
    """The library's photos, by their files' names and by the numbers that are all of a name (FA-00005.jpg)."""

    def __init__(self, con: sqlite3.Connection):
        self.by_name, self.by_number, self.paths = defaultdict(set), defaultdict(set), {}
        for path, image_id in con.execute("""SELECT path, image_id FROM file WHERE NOT missing AND image_id IS NOT NULL
                                             ORDER BY path DESC"""):
            name = _name(path)
            self.by_name[name].add(image_id)
            self.by_number[_bare(name.rpartition(".")[0] or name)].add(image_id)
            self.paths[image_id] = path

    def find(self, files: list[str], number: str) -> set[int]:
        for name in (n for text in files for n in re.split(r"[;\n]", text) if n.strip()):
            if found := self.by_name.get(_name(name)):
                return found
        return self.by_number.get(_bare(number), set()) if number else set()


# ---- what would change ----------------------------------------------------------------------------------------------

def look(con: sqlite3.Connection, table: Path, columns: Columns, replace: bool = False) -> list[Row]:
    """What each row of the table would do. Writes nothing."""
    names, read = sheets.read(table, columns.sheet, columns.header)
    columns.check(names, table.name)
    photos, out, taken, named = _Photos(con), [], {}, {}
    for number, cells in read:
        files, id_text = columns.all("file", cells), columns.one("number", cells)
        row = Row(number, id_text or "; ".join(files))
        out.append(row)
        found = photos.find(files, id_text)
        if len(found) != 1:
            row.problems.append("no such photo here" if not found else f"{len(found)} photos have this name")
            continue
        (image_id,) = found
        if image_id in taken:
            row.problems.append(f"the same photo as row {taken[image_id]}")
            continue
        taken[image_id] = number
        row.image_id, row.path = image_id, photos.paths[image_id]
        _words(con, row, columns, cells, replace)
        _tags(con, row, columns, cells)
        _date(con, row, columns, cells, replace)
        if _place(con, row, columns, cells, replace):
            _place_said(con, row, columns, cells, replace, named)
    return out


def _words(con: sqlite3.Connection, row: Row, columns: Columns, cells: dict, replace: bool) -> None:
    try:
        caption = comments._text(columns.one("caption", cells))
        said = {lang: comments._text(columns.one(f"caption:{lang}", cells)) for lang in i18n.installed()}
    except comments.Problem as e:
        row.problems.append(f"caption: {e}")
        return
    now = con.execute("SELECT id, text FROM comment WHERE image_id = ? AND kind = 'caption'",
                      (row.image_id,)).fetchone()
    if not caption:
        if any(said.values()):
            row.problems.append("caption: only in other languages, so there is nothing to put them beside")
        return
    if now is None or now["text"] != caption:
        if now is not None and not replace and not _from_file(con, row.image_id):
            row.kept.append("caption")
            return  # the other languages say the table's caption, not the one that stays
        row.caption = caption
    have = wording.of(con, "caption", now["id"])["text"] if now is not None else {}
    for lang, text in said.items():
        if not text or have.get(lang) == text:
            continue
        if have.get(lang) and not replace:
            row.kept.append(f"caption:{lang}")
        else:
            row.said[f"text:{lang}"] = text


def _from_file(con: sqlite3.Connection, image_id: int) -> bool:
    """Whether a photo's caption is still the one its file had (imports.py keeps the start of it), not a person's."""
    row = con.execute("""SELECT c.text, i.value FROM comment c JOIN imported i ON i.image_id = c.image_id
                         WHERE c.image_id = ? AND c.kind = 'caption' AND c.account_id IS NULL AND c.edited_at IS NULL
                           AND i.kind = 'caption' ORDER BY i.at DESC LIMIT 1""", (image_id,)).fetchone()
    return row is not None and " ".join(row["text"].split()).startswith(" ".join(row["value"].split()))


def _tags(con: sqlite3.Connection, row: Row, columns: Columns, cells: dict) -> None:
    # "city (by the sign on the shop)" is the tag "city": what is in brackets is about this one photo
    given = {catalog.tag_name(_plain(t)) for text in columns.all("tags", cells)
             for t in re.split(r"[;\n]", text)} - {""}
    here = dict(con.execute("""SELECT t.name, it.source FROM image_tag it JOIN tag t ON t.id = it.tag_id
                               WHERE it.image_id = ? AND it.source IN ('user', 'not')""", (row.image_id,)))
    row.tags = sorted(given - set(here))
    row.kept += [f"tag taken off: {t}" for t in sorted(given) if here.get(t) == "not"]


def _date(con: sqlite3.Connection, row: Row, columns: Columns, cells: dict, replace: bool) -> None:
    said, exactly = columns.all("date", cells), columns.one("precision", cells)
    precision = columns.precision.get(exactly.casefold()) or columns.precision.get(_plain(exactly).casefold())
    if exactly and precision is None:
        row.problems.append(f"date: the columns file doesn't say what {exactly!r} means for how exactly it is known")
        return
    if not said and precision != "unknown":
        return
    span, why = None, ""
    for text in said if precision != "unknown" else ():  # the first that can be read
        try:
            span = dates.photo_date(_known(con, text, precision, columns), dates.south(con), events.day_first(con))
            break
        except (events.Problem, dates.Problem) as e:
            why = why or f"date: {e}"
    if span is None and precision != "unknown":
        row.problems.append(why)
        return
    now = con.execute("SELECT taken_at, taken_at_source, date_text FROM image WHERE id = ?", (row.image_id,)).fetchone()
    by_hand = now["taken_at_source"] == "user"
    if span is None:
        same = now["taken_at"] is None
    elif by_hand:
        same = now["date_text"] == span.text
    else:  # the day the photo has by itself needs no one to say it
        same = (span.exact and now["taken_at_source"] != "mtime"
                and (now["taken_at"] or "")[:10] == span.first.isoformat())
    if same:
        return
    if by_hand and not replace:
        row.kept.append("date")
    else:
        row.date = span.text if span else ""


def _known(con: sqlite3.Connection, text: str, precision: str | None, columns: Columns) -> str:
    """A date as the date box takes it. A table that has a whole day for every photo says beside it how much of the day
    is known: July 1, 1932 to the year is 1932."""
    for pattern, date in columns.dates:
        if m := pattern.search(text):
            return m.expand(date)
    dotted = re.fullmatch(r"\d{1,2}\.\d{1,2}\.\d{4}", text) is not None  # the day comes first, whoever writes it so
    if not dotted and precision is None:
        return text
    try:
        day = events.exact_date(text, dotted or events.day_first(con)).sort
    except events.Problem:
        return text
    if len(day) < 10:
        return day
    return {"month": day[:7], "year": day[:4], "decade": f"{day[:3]}0s"}.get(precision, day)


def _place(con: sqlite3.Connection, row: Row, columns: Columns, cells: dict, replace: bool) -> bool:
    """Returns whether the photo is, or will be, where the table has it."""
    text = columns.one("spot", cells)
    if not text:
        return False
    if (spot := places.spot_in(text)) is None:
        row.problems.append(f"place: {text!r} isn't a latitude and a longitude")
        return False
    wanted = (*places.check_spot(*spot), places.place_name(columns.one("place", cells)))
    now = con.execute("SELECT lat, lon, name FROM image_place WHERE image_id = ?", (row.image_id,)).fetchone()
    if now is not None and tuple(now) == wanted:
        return True
    if now is not None and not replace:
        row.kept.append("place")
        return False
    row.place = wanted
    return True


def _place_said(con: sqlite3.Connection, row: Row, columns: Columns, cells: dict, replace: bool, named: dict) -> None:
    """What the place is called in other languages. It is said once for all the photos there (wording.KINDS), so the
    first row of a place says it, and a later one that says otherwise is told of. named: {(place, language): (row,
    name)} so far."""
    name = places.place_name(columns.one("place", cells))
    said = {lang: text for lang in i18n.installed() if (text := places.place_name(columns.one(f"place:{lang}", cells)))}
    if not said:
        return
    if not name:
        row.problems.append("place: only in other languages, so there is nothing to put them beside")
        return
    have = wording.of(con, "place", name)["name"]
    for lang, text in said.items():
        first, there = named.setdefault((name, lang), (row.number, text))
        if there != text:
            row.problems.append(f"place:{lang}: {name!r} is {there!r} in row {first}")
        elif first != row.number or have.get(lang) == text:
            continue
        elif have.get(lang) and not replace:
            row.kept.append(f"place:{lang}")
        else:
            row.place_name = name
            row.said_place[f"name:{lang}"] = text


# ---- saved ----------------------------------------------------------------------------------------------------------

def save(con: sqlite3.Connection, rows: list[Row], called: str) -> int | None:
    """Make the changes look() found, all of them or none, as one that can be undone. Returns the change's id, None when
    nothing changed."""
    rows = [r for r in rows if r.changes]
    if not rows:
        return None
    ids = json.dumps([r.image_id for r in rows])
    named = json.dumps([r.place_name for r in rows if r.said_place])
    among = "IN (SELECT value FROM json_each(?))"

    def touched(new):
        return [("comment", f"image_id {among} AND kind = 'caption'", (ids,)),
                ("wording", f"""comment_id IN (SELECT id FROM main.comment WHERE image_id {among} AND kind = 'caption')
                                OR place_name {among}""", (ids, named)),
                ("tag", "id > ?", (new["tag"],)), ("image_tag", f"image_id {among}", (ids,)),
                ("image", f"id {among}", (ids,)), ("image_place", f"image_id {among}", (ids,))]

    tags, dated = defaultdict(list), defaultdict(list)
    summary = f"Brought in {called} ({len(rows)} photos)"
    try:
        with changes.tracking(con, access.EVERYONE, "words", summary, touched) as kept:
            for r in rows:
                if r.caption is not None:
                    comments.set_caption(con, r.image_id, r.caption, None)
                if r.said:
                    caption_id = con.execute("SELECT id FROM comment WHERE image_id = ? AND kind = 'caption'",
                                             (r.image_id,)).fetchone()[0]
                    wording.save(con, "caption", caption_id, r.said, None)
                if r.place:
                    places.place_photo(con, r.image_id, *r.place[:2], None, r.place[2])
                if r.said_place:
                    wording.save(con, "place", r.place_name, r.said_place, None)
                for t in r.tags:
                    tags[t].append(r.image_id)
                if r.date is not None:
                    dated[r.date].append(r.image_id)
            for name, image_ids in tags.items():
                tagging.add(con, image_ids, name)
            for text, image_ids in dated.items():
                if text:
                    tagging.set_date(con, image_ids, text)
                else:  # nobody knows: not the day someone wrote in the file to have one there
                    con.execute(f"""UPDATE image SET taken_at = NULL, taken_at_source = NULL, date_text = NULL,
                                    date_from = NULL, date_to = NULL WHERE id {among}""", (json.dumps(image_ids),))
    except BaseException:
        con.rollback()
        raise
    tagging.reindex_many(con, [r.image_id for r in rows])
    con.commit()
    return kept.id


def report(path: Path, rows: list[Row]) -> None:
    """What each row does, as a CSV file that a spreadsheet opens."""
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        out = csv.writer(f)
        out.writerow(["row", "photo in the table", "file here", "caption", "caption in", "tags", "date", "place",
                      "place in", "kept as it is here", "can't be used"])
        for r in rows:
            out.writerow([r.number, r.called, r.path, r.caption or "", " ".join(k.partition(":")[2] for k in r.said),
                          "; ".join(r.tags), "not known" if r.date == "" else r.date or "",
                          " ".join(str(p) for p in r.place or ()),
                          " ".join(k.partition(":")[2] for k in r.said_place), "; ".join(r.kept),
                          "; ".join(r.problems)])
