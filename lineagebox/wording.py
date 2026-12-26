"""The family's own words in other languages: a person's name, a photo's caption, a tag, an album's name and words, a
document's title and summary. Emma's cousins in Osaka read her name and the caption of her birthday in Japanese, and
she reads theirs in English.

What was written first stays where it is (person.name, a caption's comment.text...), in whatever language that was,
and is what everyone sees who has nothing better: a wording is only ever added beside it (the table wording, one row
for each language and field). Whoever uses the site in a language (i18n.py) sees the words written in it.

Pages don't ask for wordings one by one. While a page is made for someone, the catalog's tables read as if the words
in their language were the ones written (columns(), put in place by access.scope), so every list, slideshow and name
box has them. Changes and everything the worker does read and write the words themselves; so do files made for other
programs (as_written). A tag is the exception: its name is its address, so pages show another word for it (tag_words).

Search finds all of them, whatever language it is used in (search.index_image), and a name typed in any of them means
the person who has it (people.existing_person_id).
"""
import json
import sqlite3
from dataclasses import dataclass

from lineagebox import clock, errors, i18n
from lineagebox.catalog import tag_name

# Pages that compare names with what a file or a text says, or write the catalog out for other programs: they have the
# words as they were written
AS_WRITTEN = ("/family/export", "/family/import", "/family/read", "/family/names", "/original/", "/download/")


class Problem(errors.Problem):
    """Words that can't be saved; the message is shown to whoever wrote them."""


def _line(most: int):
    return lambda text: " ".join(text.split())[:most]


def _caption(text: str) -> str:
    from lineagebox import comments  # it needs the search, which needs this module
    return comments._text(text)


@dataclass(frozen=True)
class Kind:
    """Something with words: its table, the column its rows are known by, wording's column for it, and each field that
    can be said in other languages with how its text is tidied (as the words themselves are: albums.NAME and ABOUT,
    historical.TITLE_LIMIT and SUMMARY_LIMIT, catalog.tag_name)."""
    table: str
    id: str
    column: str
    fields: dict


KINDS = {
    "person": Kind("person", "id", "person_id", {"name": _line(200)}),
    "caption": Kind("comment", "id", "comment_id", {"text": _caption}),
    "tag": Kind("tag", "id", "tag_id", {"name": tag_name}),
    "album": Kind("album", "id", "album_id", {"name": _line(120), "about": _line(500)}),
    "paper": Kind("document", "image_id", "paper_id", {"title": _line(200), "summary": _line(1000)}),
}


COLUMNS = tuple(k.column for k in KINDS.values())


def of(con: sqlite3.Connection, kind: str, item_id: int) -> dict[str, dict[str, str]]:
    """Each field's words for the form that changes them: {field: {"": as written, "ru": in Russian...}}."""
    k = KINDS[kind]
    row = con.execute(f"SELECT {', '.join(k.fields)} FROM main.{k.table} WHERE {k.id} = ?", (item_id,)).fetchone()
    out = {f: {"": (row[f] if row else None) or ""} for f in k.fields}
    for r in con.execute(f"SELECT field, lang, text FROM main.wording WHERE {k.column} = ?", (item_id,)):
        if r["field"] in out:
            out[r["field"]][r["lang"]] = r["text"]
    return out


def save(con: sqlite3.Connection, kind: str, item_id: int, said: dict[str, str], account_id: int | None) -> None:
    """Keep what a form of other languages sent: {"name:ru": "Эмма"}, as many languages and fields as it has. Empty
    takes that wording away. On a connection that sees everything; the caller checked that the words are the
    viewer's to change. Doesn't commit."""
    k = KINDS[kind]
    for key, text in said.items():
        field, _, lang = key.partition(":")
        if field not in k.fields or lang not in i18n.installed():
            raise Problem("There are no such words, or no such language.")
        text = k.fields[field](text)
        where = (item_id, lang, field)
        if not text:
            con.execute(f"DELETE FROM main.wording WHERE {k.column} = ? AND lang = ? AND field = ?", where)
        elif not con.execute(f"""UPDATE main.wording SET text = ?, account_id = ?, at = ?
                                 WHERE {k.column} = ? AND lang = ? AND field = ? AND text != ?""",
                             (text, account_id, clock.now(), *where, text)).rowcount:
            con.execute(f"""INSERT OR IGNORE INTO main.wording({k.column}, lang, field, text, account_id, at)
                            VALUES (?, ?, ?, ?, ?, ?)""", (*where, text, account_id, clock.now()))


def spec(kind: str, item_id: int):
    """What saving wordings may touch, for its Undo (changes.tracking)."""
    return lambda new: [("wording", f"{KINDS[kind].column} = ?", (item_id,))]


def move(con: sqlite3.Connection, kind: str, item_id: int, into: int) -> list[sqlite3.Row]:
    """Two that are one now: the first's wordings go to the second, which keeps its own where it has any. Returns the
    second's, if it was given any."""
    column = KINDS[kind].column
    if not con.execute(f"UPDATE OR IGNORE wording SET {column} = ? WHERE {column} = ?", (into, item_id)).rowcount:
        return []
    return con.execute(f"SELECT * FROM wording WHERE {column} = ?", (into,)).fetchall()


def photos(con: sqlite3.Connection, wordings) -> set[int]:
    """The photos found by these wordings (rows of the table), to be searched again once they change."""
    ids = {c: json.dumps(sorted({w[c] for w in wordings if w[c] is not None}))
           for c in ("person_id", "comment_id", "tag_id", "paper_id")}
    among = "IN (SELECT value FROM json_each(:{}))".format
    return {r[0] for r in con.execute(f"""
        SELECT image_id FROM main.face WHERE person_id {among("person_id")}
        UNION SELECT image_id FROM main.image_person WHERE person_id {among("person_id")}
        UNION SELECT paper_id FROM main.paper_person WHERE person_id {among("person_id")}
        UNION SELECT c.image_id FROM main.citation c JOIN main.document d ON d.image_id = c.image_id
              WHERE c.person_id {among("person_id")}
        UNION SELECT image_id FROM main.comment WHERE id {among("comment_id")}
        UNION SELECT image_id FROM main.image_tag WHERE tag_id {among("tag_id")}
        UNION SELECT value FROM json_each(:paper_id)""", ids)}


# ---- shown -----------------------------------------------------------------------------------------------------------

def as_written(method: str, path: str) -> bool:
    """Whether a request reads the words as they were written: every change (what it reads it may write back), and the
    pages of AS_WRITTEN. A video asked for is made of what the page showed."""
    if method not in ("GET", "HEAD"):
        return not path.endswith("/video")
    return path.startswith(AS_WRITTEN)


def columns(con: sqlite3.Connection, lang: str) -> dict[str, str]:
    """The tables some of whose words are written in this language, each with its columns as a view of it reads them:
    the words in the language where there are any, else as written. For access.scope. Nothing with one language."""
    if len(i18n.installed()) == 1 or lang not in i18n.installed():
        return {}
    there = {(r[0], r[1]) for r in con.execute(f"""
        SELECT DISTINCT field, CASE {' '.join(f"WHEN {k.column} IS NOT NULL THEN '{name}'" for name, k in KINDS.items())}
        END FROM main.wording WHERE lang = ?""", (lang,))}
    out = {}
    for name, k in KINDS.items():
        said = [f for f in k.fields if (f, name) in there]
        if name == "tag" or not said:
            continue
        out[k.table] = ", ".join(
            f"""coalesce((SELECT w.text FROM main.wording w WHERE w.{k.column} = {k.table}.{k.id}
                          AND w.lang = '{lang}' AND w.field = '{c}'), {k.table}.{c}) AS {c}""" if c in said else c
            for c in (r["name"] for r in con.execute(f"PRAGMA main.table_info({k.table})")))
    return out


def tag_words(con: sqlite3.Connection, lang: str) -> dict[str, str]:
    """The tags said in this language: {tag: the word for it}."""
    if len(i18n.installed()) == 1:
        return {}
    return dict(con.execute("""SELECT t.name, w.text FROM main.wording w JOIN main.tag t ON t.id = w.tag_id
                               WHERE w.lang = ?""", (lang,)))


def tag_meant(con: sqlite3.Connection, typed: str) -> str:
    """The tag a word typed means: the one of that name, else the one tag said so in some language, else a new one."""
    name = tag_name(typed)
    if con.execute("SELECT 1 FROM tag WHERE name = ?", (name,)).fetchone():
        return name
    found = con.execute("""SELECT DISTINCT t.name FROM main.wording w JOIN main.tag t ON t.id = w.tag_id
                           WHERE w.text = ? LIMIT 2""", (name,)).fetchall()
    return found[0][0] if len(found) == 1 else name


# ---- searched ----------------------------------------------------------------------------------------------------------

def with_others(kind: str, field: str, alias: str) -> str:
    """SQL for the search index: a field of the row called alias, followed by its wordings in every language."""
    k = KINDS[kind]
    return f"""({alias}.{field} || coalesce((SELECT ' ' || group_concat(w.text, ' ') FROM wording w
                WHERE w.{k.column} = {alias}.{k.id} AND w.field = '{field}'), ''))"""


def of_tags(con: sqlite3.Connection, names) -> list[str]:
    """What these tags are called in other languages."""
    return [r[0] for r in con.execute("""SELECT w.text FROM wording w JOIN tag t ON t.id = w.tag_id
                                         WHERE t.name IN (SELECT value FROM json_each(?)) ORDER BY w.id""",
                                      (json.dumps(sorted(set(names))),))]
