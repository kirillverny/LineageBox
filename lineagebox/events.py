"""Life events of people and couples (birth, death, marriage, divorce, graduation, moving house...), with dates and
places as GEDCOM writes them, and people's names in parts (given name and surname) with their other names.

Dates are kept as GEDCOM date values, so what is known is kept as it is known: "12 JUN 1984", "JUN 1984", "1984",
"ABT 1950", "BEF 1960", "BET 1950 AND 1955". Each also has a sort date (ISO: "1984-06-12", "1984-06", "1984"), for
ordering and ages. People type dates however they like (see parse_date).

person.birth_date and person.deceased are kept in step with the BIRT and DEAT events (see sync_person): ages in
tours, the family tree's order and the partner rules read them.
"""
import json
import re
import sqlite3
import uuid
from dataclasses import dataclass
from datetime import date

from lineagebox import date_words, errors, i18n
from lineagebox.i18n import N_, gettext, pgettext

# GEDCOM 7 event tags people can add, with what the pages call them, roughly in the order of a life. BIRT and DEAT
# are a person's; MARR and DIV a couple's; EVEN is anything else, described by its type.
PERSON_EVENTS = {"BIRT": N_("Born"), "ADOP": N_("Adopted"), "BAPM": N_("Baptized"), "CHR": N_("Christened"),
                 "BLES": N_("Blessed"), "FCOM": N_("First communion"), "BARM": N_("Bar mitzvah"),
                 "BASM": N_("Bat mitzvah"), "CONF": N_("Confirmed"), "GRAD": N_("Graduated"), "EDUC": N_("Studied"),
                 "OCCU": N_("Worked as"), "MILI": N_("Military service"), "RESI": N_("Lived in"),
                 "CENS": N_("In a census"), "EMIG": N_("Emigrated"), "IMMI": N_("Immigrated"),
                 "NATU": N_("Naturalized"), "NATI": N_("Nationality"), "RELI": N_("Religion"), "ORDN": N_("Ordained"),
                 "TITL": N_("Title"), "RETI": N_("Retired"), "WILL": N_("Made a will"), "DEAT": N_("Died"),
                 "BURI": N_("Buried"), "CREM": N_("Cremated"), "PROB": N_("Probate"), "EVEN": N_("Other event")}
COUPLE_EVENTS = {"ENGA": N_("Engaged"), "MARB": N_("Banns read"), "MARL": N_("Marriage license"),
                 "MARC": N_("Marriage contract"), "MARS": N_("Marriage settlement"), "MARR": N_("Married"),
                 "DIVF": N_("Divorce filed"), "DIV": N_("Divorced"), "ANUL": N_("Annulled"), "EVEN": N_("Other event")}
ONE_EACH = {"BIRT", "DEAT", "BURI", "CREM"}  # a person has at most one of these
# GEDCOM attributes: what they are is their value (the type column here, "Teacher" for OCCU), which GEDCOM 7 writes
# as the payload ("1 OCCU Teacher"). The pages ask "What" for these, as for an EVEN.
ATTRIBUTES = {"OCCU", "EDUC", "RESI", "NATI", "RELI", "TITL"}
PLACE_MOST, KIND_MOST, NOTE_MOST = 200, 80, 20_000  # characters in an event's place, what it was and its note, typed
NAME_TYPES = {"birth": N_("Birth name"), "married": N_("Married name"), "aka": N_("Also known as"),
              "nickname": N_("Nickname")}
# name particles that belong to the surname: "Anna Van Dyke"
PARTICLES = {"van", "von", "de", "der", "den", "del", "della", "di", "da", "du", "la", "le", "st", "st.", "mac", "ter"}
# what follows a surname and isn't one: "Tom Miller III". Spelled out ("Senior") it may be a surname.
SUFFIXES = {"jr", "sr", "ii", "iii", "iv"}
# names written in Chinese characters, kana or Hangul
_SURNAME_FIRST = re.compile("[\u3005\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uac00-\ud7a3\uf900-\ufaff]")

MONTHS = ("JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC")
_MONTH_NAMES = {m.lower(): i for i, m in enumerate(MONTHS, 1)}
_MONTH_NAMES.update({name: i for i, name in enumerate(
    ("january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november",
     "december"), 1)})
_MONTH_NAMES["sept"] = 9
_QUALIFIERS = {"about": "ABT", "abt": "ABT", "around": "ABT", "circa": "ABT", "ca": "ABT", "c": "ABT", "~": "ABT",
               "estimated": "EST", "est": "EST", "calculated": "CAL", "cal": "CAL",
               "before": "BEF", "bef": "BEF", "after": "AFT", "aft": "AFT"}
_WORDS = {"ABT": "about", "EST": "estimated", "CAL": "calculated", "BEF": "before", "AFT": "after"}
ABOUT = 2  # years either way that "about 1950" may mean, where dates are checked against each other (span)


class Problem(errors.Problem):
    """A date, place or event that cannot be used; the message is shown to the person who typed it."""


@dataclass(frozen=True)
class Date:
    gedcom: str       # "12 JUN 1984", "ABT 1950", "BET 1950 AND 1955"
    sort: str         # "1984-06-12", "1950", "1950"


# ---- dates ---------------------------------------------------------------------------------------------------------

def day_first(con) -> bool:
    """Whether dates written all in numbers are day first, 25/12/1990 (Settings → Whose photos), not month first."""
    row = con.execute("SELECT value FROM settings WHERE key = 'day_first'").fetchone()
    return bool(row and json.loads(row[0]))


def parse_date(text: str, day_first: bool = False) -> Date | None:
    """A date as people type it, or as GEDCOM writes it: "1984-06-12", "June 12, 1984", "12 Jun 1984", "6/12/1984"
    (month first, or with day_first day first), "Jun 1984", "1984", "about 1950", "c.1950", "before 1960", "between
    1950 and 1955", "1950-1955", "from 1950", "ABT 1950". None for an empty one. Raises Problem for one it can't read,
    or a range that ends before it starts."""
    text = " ".join(date_words.english(str(text or "")).replace(",", " ").split())
    if not text:
        return None
    low = text.lower()
    if m := re.fullmatch(r"(?:bet|between)\s+(.+?)\s+(?:and|-)\s+(.+)", low) or re.fullmatch(r"(\d{4})\s*-\s*(\d{4})", low):
        a, b = _in_order(exact_date(m[1], day_first), exact_date(m[2], day_first), m)
        return Date(f"BET {a.gedcom} AND {b.gedcom}", a.sort)
    if m := re.fullmatch(r"from\s+(.+?)\s+to\s+(.+)", low):
        a, b = _in_order(exact_date(m[1], day_first), exact_date(m[2], day_first), m)
        return Date(f"FROM {a.gedcom} TO {b.gedcom}", a.sort)
    if m := re.fullmatch(r"(from|since|to|until)\s+(.+)", low):  # where someone lived from then on, or up to then
        d = exact_date(m[2], day_first)
        return Date(f"{'FROM' if m[1] in ('from', 'since') else 'TO'} {d.gedcom}", d.sort)
    m = re.fullmatch(r"(~)\s*(.+)|([a-z]+)\.?(?:\s+|(?=\d))(.+)", low)  # "about 1950", "c. 1950", "c.1950", "~1950"
    if m and (word := m[1] or m[3]) in _QUALIFIERS:
        d = exact_date(m[2] or m[4], day_first)
        return Date(f"{_QUALIFIERS[word]} {d.gedcom}", d.sort)
    return exact_date(low, day_first)


def _in_order(a: Date, b: Date, m) -> tuple[Date, Date]:
    if b.sort < a.sort[:len(b.sort)]:
        raise Problem("%(a)s comes after %(b)s: put the earlier one first.", a=m[1], b=m[2])
    return a, b


def exact_date(text: str, day_first: bool = False) -> Date:
    """One day, month or year as people type it (no "about", no range)."""
    t = text.strip().lower()
    if m := re.fullmatch(r"(\d{4})-(\d{1,2})-(\d{1,2})", t):
        return _ymd(int(m[1]), int(m[2]), int(m[3]))
    if m := re.fullmatch(r"(\d{4})-(\d{1,2})", t):
        return _ym(int(m[1]), int(m[2]))
    if m := re.fullmatch(r"(\d{1,2})([-/.])(\d{1,2})\2(\d{4})", t):  # month first in the US, day first in most places
        return _ymd(int(m[4]), int(m[3]), int(m[1])) if day_first else _ymd(int(m[4]), int(m[1]), int(m[3]))
    if m := re.fullmatch(r"(\d{4})", t):
        if m[1] == "0000":
            raise Problem("There was no year 0.")
        return Date(m[1], m[1])
    t = re.sub(r"\b(\d{1,2})(?:st|nd|rd|th)\b", r"\1", t)  # "June 12th, 1984"
    parts = [p for p in re.split(r"[\s./-]+", t) if p and p not in ("the", "of")]
    nums = [p for p in parts if p.isdigit()]
    months = [_MONTH_NAMES[p] for p in parts if p in _MONTH_NAMES]
    if len(months) == 1 and len(parts) == len(nums) + 1:
        if len(nums) == 1 and len(nums[0]) == 4:
            return _ym(int(nums[0]), months[0])
        if len(nums) == 2:
            day, year = (nums if len(nums[1]) == 4 else nums[::-1])
            if len(year) == 4:
                return _ymd(int(year), months[0], int(day))
    raise Problem("Can't read the date %(date)s. Write it like 1984-06-12, June 1984, 1984 or about 1950.",
                  date=repr(text))


def _ymd(y: int, m: int, d: int) -> Date:
    try:
        date(y, m, d)
    except ValueError:
        raise Problem("There is no %(day)s.", day=f"{y}-{m:02d}-{d:02d}") from None
    return Date(f"{d} {MONTHS[m - 1]} {y}", f"{y:04d}-{m:02d}-{d:02d}")


def _ym(y: int, m: int) -> Date:
    if not 1 <= m <= 12:
        raise Problem("There is no month %(month)s.", month=m)
    return Date(f"{MONTHS[m - 1]} {y}", f"{y:04d}-{m:02d}")


def show_date(gedcom: str | None) -> str:
    """A GEDCOM date for the pages: "12 JUN 1984" -> "June 12, 1984", "ABT 1950" -> "about 1950"."""
    if not gedcom:
        return ""
    words = []
    for token in gedcom.split():
        if token in _WORDS:
            words.append(_WORDS[token])
        elif token in ("BET", "AND", "FROM", "TO"):
            words.append(token.lower().replace("bet", "between"))
        elif token in MONTHS:
            words.append(date(2000, MONTHS.index(token) + 1, 1).strftime("%B"))
        else:
            words.append(token)
    text = " ".join(words)
    return re.sub(r"(\d{1,2}) ([A-Z][a-z]+) (\d{4})", r"\2 \1, \3", text)


def say_date(gedcom: str | None) -> str:
    """show_date in the viewer's language, to read only: a date box holds box_date."""
    if not gedcom or i18n.language() == i18n.ENGLISH:
        return show_date(gedcom)
    if m := re.fullmatch(r"(BET|FROM) (.+) (?:AND|TO) (.+)", gedcom):
        said = (pgettext("a date", "between {first} and {last}") if m[1] == "BET" else
                pgettext("a date", "from {first} to {last}"))
        return said.format(first=say_date(m[2]), last=say_date(m[3]))
    word, _, rest = gedcom.partition(" ")
    if (said := {"ABT": pgettext("a date", "about {date}"), "EST": pgettext("a date", "estimated {date}"),
                 "CAL": pgettext("a date", "calculated {date}"), "BEF": pgettext("a date", "before {date}"),
                 "AFT": pgettext("a date", "after {date}"), "FROM": pgettext("a date", "from {date}"),
                 "TO": pgettext("a date", "to {date}")}.get(word)) and rest:
        return said.format(date=say_date(rest))
    try:
        sort = exact_date(gedcom).sort
    except Problem:  # an import's own words
        return show_date(gedcom)
    return (i18n.date(sort) if len(sort) == 10 else i18n.month_year(sort) if len(sort) == 7 else
            pgettext("a date", "{year}").format(year=gedcom))


def box_date(gedcom: str | None) -> str:
    """What a date box holds of a GEDCOM date: say_date's words where parse_date reads the same date back from them,
    else show_date's."""
    said = say_date(gedcom)
    try:
        return said if (back := parse_date(said)) and back.gedcom == gedcom else show_date(gedcom)
    except Problem:
        return show_date(gedcom)


def span(gedcom: str | None, sort: str | None, about: int = ABOUT) -> tuple[str | None, str | None]:
    """The earliest and the latest a stored date can be, as sort dates, None where it doesn't say: "BEF 1900" is (None,
    "1900"), "AFT 1910" ("1910", None), "BET 1950 AND 1955" ("1950", "1955"), and an "about" is some years either way.
    A date known to a year or a month is that whole year or month: compare() goes no further than both say."""
    if not sort:
        return None, None
    first, _, rest = (gedcom or "").partition(" ")
    if about and first in ("ABT", "EST", "CAL") and sort[:4].isdecimal():
        return f"{max(int(sort[:4]) - about, 1):04d}", f"{min(int(sort[:4]) + about, 9999):04d}"
    if first in ("BET", "FROM") and (m := re.search(r" (?:AND|TO) (.+)$", rest)):
        try:
            return sort, exact_date(m[1]).sort
        except Problem:  # an import's own words: only the first is known
            return sort, None
    return None if first in ("BEF", "TO") else sort, None if first in ("AFT", "FROM") else sort


def compare(a: str, b: str) -> int:
    """Two sort dates, as far as both are known: -1 when a is before b, 1 when after, 0 when they may be the same
    ("1950" and "1950-06-12")."""
    n = min(len(a), len(b))
    return (a[:n] > b[:n]) - (a[:n] < b[:n])


def year_words(gedcom: str | None, sort: str | None) -> str:
    """The year of a stored date for a heading: "1910", or "after 1910" and "before 1900" where it is only a limit."""
    if not sort:
        return ""
    year = str(int(sort[:4])) if sort[:4].isdecimal() else sort[:4]
    return {"BEF": pgettext("a date", "before {date}"), "AFT": pgettext("a date", "after {date}")}.get(
        (gedcom or "").split(" ")[0], "{date}").format(date=year)


def birth_iso(sort: str | None) -> str | None:
    """A sort date as person.birth_date (a whole date, for ages): only when the day is known."""
    return sort if sort and re.fullmatch(r"\d{4}-\d{2}-\d{2}", sort) else None


# ---- events --------------------------------------------------------------------------------------------------------

def for_person(con: sqlite3.Connection, pid: int) -> list[sqlite3.Row]:
    """pid's own events and those of their couples, in date order (undated last)."""
    return con.execute("""SELECT e.*, CASE WHEN e.person_id IS NULL
                                       THEN (SELECT name FROM person WHERE id = CASE e.couple_a WHEN :p THEN e.couple_b
                                                                                 ELSE e.couple_a END) END AS partner
                          FROM event e WHERE e.person_id = :p OR :p IN (e.couple_a, e.couple_b)
                          ORDER BY e.sort_date IS NULL, e.sort_date, e.id""", {"p": pid}).fetchall()


def label(e: sqlite3.Row) -> str:
    """What the pages call an event (one of for_person's): "Married James Miller", "Worked as Teacher", "Lived in"."""
    said = gettext((COUPLE_EVENTS if e["person_id"] is None else PERSON_EVENTS).get(e["tag"], e["tag"]))
    if e["type"] and e["tag"] == "EVEN":
        said = e["type"]
    elif e["type"] and e["tag"] in ATTRIBUTES:
        said = pgettext("a life event, as Worked as Teacher", "{event} {what}").format(event=said, what=e["type"])
    if not e["partner"]:
        return said
    with_whom = {"MARR": pgettext("a life event, as Married James", "{event} {name}"),
                 "DIV": pgettext("a life event, as Divorced from James", "{event} from {name}"),
                 "ENGA": pgettext("a life event, as Engaged to James", "{event} to {name}")}
    return with_whom.get(e["tag"], pgettext("a life event", "{event} with {name}")).format(
        event=said, name=e["partner"])


def save(con: sqlite3.Connection, event_id: int | None, *, tag: str, person_id: int | None = None,
         couple: tuple[int, int] | None = None, date_text: str | None = "", place: str | None = "",
         kind: str | None = "", note: str | None = "") -> int:
    """Add or change an event. A date, place, kind or note given as None wasn't said (a form with no box for it): on an
    event that is there already it stays as it is. So does one sent back as it was read, whatever an import wrote there
    (a date in words, a note longer than one typed here). Raises Problem. Doesn't commit."""
    tag = tag.upper()
    allowed = PERSON_EVENTS if person_id is not None else COUPLE_EVENTS
    if tag not in allowed or (person_id is None) == (couple is None):
        raise Problem("Unknown kind of event.")
    if couple is not None:
        a, b = min(couple), max(couple)
        if not con.execute("SELECT 1 FROM partner WHERE a = ? AND b = ?", (a, b)).fetchone():
            raise Problem("They are not partners: add the partner first.")
    if event_id is None and person_id is not None and tag in ONE_EACH:
        if row := con.execute("SELECT id FROM event WHERE person_id = ? AND tag = ?", (person_id, tag)).fetchone():
            event_id = row[0]  # there is one already: this changes it
    was = con.execute("SELECT * FROM event WHERE id = ?", (event_id,)).fetchone() if event_id is not None else None
    if date_text is None or was and was["date"] and same_date(date_text, was["date"]):
        gedcom, sort = (was["date"], was["sort_date"]) if was else (None, None)
    else:
        d = parse_date(date_text, day_first(con))
        if d and not 1000 <= int(d.sort[:4]) <= date.today().year:  # typed: an imported tree may go back further
            raise Problem(N_("%(date)s: a year from 1000 to this one, please.") if int(d.sort[:4]) < 1000 else
                          N_("%(date)s hasn't come yet."), date=date_text.strip())
        gedcom, sort = (d.gedcom, d.sort) if d else (None, None)
    one_line = lambda text: " ".join(text.split())  # noqa: E731
    lines = lambda text: text.replace("\r\n", "\n").strip()  # noqa: E731
    place = _typed(place, was and was["place"], one_line, PLACE_MOST, "place")
    kind = _typed(kind, was and was["type"], one_line, KIND_MOST, "description")
    note = _typed(note, was and was["note"], lines, NOTE_MOST, "note")
    if tag == "EVEN" and not kind:
        raise Problem("Say what the event was.")
    a, b = (min(couple), max(couple)) if couple else (None, None)
    values = (person_id, a, b, tag, kind, gedcom, sort, place, note)
    if event_id is None:
        event_id = con.execute("""INSERT INTO event(person_id, couple_a, couple_b, tag, type, date, sort_date, place,
                                                    note) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""", values).lastrowid
    else:
        con.execute("""UPDATE event SET person_id = ?, couple_a = ?, couple_b = ?, tag = ?, type = ?, date = ?,
                       sort_date = ?, place = ?, note = ? WHERE id = ?""", (*values, event_id))
    if person_id is not None:
        sync_person(con, person_id)
    return event_id


def same_date(text: str, gedcom: str | None) -> bool:
    """Whether a date typed is the stored one as the pages show it: a form sent back with its date untouched."""
    text = " ".join(text.split())
    return bool(gedcom and text) and text in (show_date(gedcom), gedcom)


def _typed(text: str | None, was: str | None, tidy, most: int, what: str) -> str | None:
    """What a field of an event is to hold: as it was when nothing was said, or when it came back unchanged."""
    if text is None or was and tidy(text) == tidy(was):
        return was
    text = tidy(text)
    if len(text) > most:
        said = {"place": N_("That place is too long: %(most)s characters at most."),
                "description": N_("That description is too long: %(most)s characters at most."),
                "note": N_("That note is too long: %(most)s characters at most.")}[what]
        raise Problem(said, most=i18n.number(most))
    return text or None


def delete(con: sqlite3.Connection, event_id: int) -> None:
    row = con.execute("SELECT person_id FROM event WHERE id = ?", (event_id,)).fetchone()
    con.execute("DELETE FROM event WHERE id = ?", (event_id,))
    if row and row[0] is not None:
        sync_person(con, row[0])


def sync_person(con: sqlite3.Connection, pid: int) -> None:
    birth = con.execute("SELECT sort_date FROM event WHERE person_id = ? AND tag = 'BIRT'", (pid,)).fetchone()
    died = con.execute("SELECT 1 FROM event WHERE person_id = ? AND tag IN ('DEAT', 'BURI', 'CREM')", (pid,)).fetchone()
    con.execute("UPDATE person SET birth_date = ?, deceased = ? WHERE id = ?",
                (birth_iso(birth[0]) if birth else None, int(died is not None), pid))


def set_deceased(con: sqlite3.Connection, pid: int, deceased: bool) -> None:
    """The "passed away" box: a death with no date, or none."""
    if deceased:
        if not con.execute("SELECT 1 FROM event WHERE person_id = ? AND tag = 'DEAT'", (pid,)).fetchone():
            con.execute("INSERT INTO event(person_id, tag) VALUES (?, 'DEAT')", (pid,))
    else:
        con.execute("DELETE FROM event WHERE person_id = ? AND tag IN ('DEAT', 'BURI', 'CREM')", (pid,))
    sync_person(con, pid)


def move(con: sqlite3.Connection, old: int, new: int) -> None:
    """old is merged into new: old's events become new's. One new already has (a birth...) only fills in what that
    one lacks, and the day where it says the year alone."""
    for row in con.execute("SELECT id, tag FROM event WHERE person_id = ?", (old,)).fetchall():
        there = con.execute("SELECT id FROM event WHERE person_id = ? AND tag = ?",
                            (new, row["tag"])).fetchone() if row["tag"] in ONE_EACH else None
        if there:
            _join(con, row["id"], there["id"])
        else:
            con.execute("UPDATE event SET person_id = ? WHERE id = ?", (new, row["id"]))
    sync_person(con, new)


def move_couple(con: sqlite3.Connection, old_pair: tuple[int, int], new_pair: tuple[int, int]) -> None:
    """One of a couple is merged into someone: the couple's events go to the new couple. One that couple has already,
    with nothing in it that says otherwise (both entries of a wife came with the wedding), is the same event."""
    there = con.execute("SELECT * FROM event WHERE couple_a = ? AND couple_b = ?",
                        (min(new_pair), max(new_pair))).fetchall()
    for e in con.execute("SELECT * FROM event WHERE couple_a = ? AND couple_b = ?",
                         (min(old_pair), max(old_pair))).fetchall():
        same = next((t for t in there if t["tag"] == e["tag"] and (e["tag"] != "EVEN" or t["type"] == e["type"])
                     and all(not t[k] or not e[k] or t[k] == e[k] or k == "date" and (_closer(t, e) or _closer(e, t))
                             for k in ("type", "date", "place"))), None)
        if same:
            _join(con, e["id"], same["id"])
            there.remove(same)  # two weddings of theirs are two here
        else:
            con.execute("UPDATE event SET couple_a = ?, couple_b = ? WHERE id = ?",
                        (min(new_pair), max(new_pair), e["id"]))


def _closer(a: sqlite3.Row, b: sqlite3.Row) -> bool:
    """Whether event a's date is b's, known better: "May 5, 1950", where b says "1950" or "about 1950"."""
    exact = all(e["sort_date"] and span(e["date"], e["sort_date"], 0) == (e["sort_date"],) * 2 for e in (a, b))
    return exact and len(a["sort_date"]) > len(b["sort_date"]) and a["sort_date"].startswith(b["sort_date"])


def _join(con: sqlite3.Connection, old: int, kept: int) -> None:
    """Two events that are one: the one kept takes what it lacks from the other, a note of its own as well, and what
    refers to it (documents and sources cited for it, stories told about it); the other goes."""
    was, now = (con.execute("SELECT * FROM event WHERE id = ?", (e,)).fetchone() for e in (old, kept))
    when = was if not (now["date"] or now["sort_date"]) or _closer(was, now) else now
    notes = [n for n in dict.fromkeys((now["note"], was["note"])) if n]
    con.execute("UPDATE event SET date = ?, sort_date = ?, place = ?, type = ?, note = ? WHERE id = ?",
                (when["date"], when["sort_date"], now["place"] or was["place"], now["type"] or was["type"],
                 "\n\n".join(notes) or None, kept))
    con.execute("""UPDATE citation SET event_id = :kept WHERE event_id = :old
                   AND image_id NOT IN (SELECT image_id FROM citation WHERE event_id = :kept)""",
                {"old": old, "kept": kept})
    con.execute("""UPDATE source_citation SET event_id = :kept WHERE event_id = :old
                   AND NOT EXISTS (SELECT 1 FROM source_citation s WHERE s.event_id = :kept
                                   AND s.source_id = source_citation.source_id AND s.page IS source_citation.page)""",
                {"old": old, "kept": kept})
    con.execute("UPDATE story SET event_id = ? WHERE event_id = ?", (kept, old))
    con.execute("DELETE FROM event WHERE id = ?", (old,))


# ---- names ---------------------------------------------------------------------------------------------------------

def split_name(name: str) -> tuple[str, str | None]:
    """(given names, surname) suggested for a name: the last word is the surname, with the particles before it
    ("Anna Van Dyke" -> Anna, Van Dyke). A Jr. or III after it is in neither: it stays in the whole name. One word
    is a given name only (Grandpa, Rex)."""
    words = name.split()
    while len(words) > 1 and words[-1].strip(".,").lower() in SUFFIXES:
        words.pop()
        words[-1] = words[-1].rstrip(",")  # "Bob Hill, Sr."
    if len(words) < 2:
        return name.strip(), None
    start = len(words) - 1
    while start > 1 and words[start - 1].lower() in PARTICLES:
        start -= 1
    return " ".join(words[:start]), " ".join(words[start:])


def first_name(person) -> str:
    """What someone (their name, given_name and surname) is called in a few words: "Anna" for Anna Van Dyke, and the
    given names whole where the surname is written first (Нара Анна Петровна: Анна Петровна). A name that isn't those
    parts, as in another language, may start with the surname, so it is said whole; so is a Chinese, Japanese or
    Korean one, which often has no space to tell the surname by."""
    name, given, surname = (" ".join((person[k] or "").split()) for k in ("name", "given_name", "surname"))
    if given and surname and name.casefold() == f"{surname} {given}".casefold():
        return given
    first = (name.split() or [""])[0]
    if _SURNAME_FIRST.match(name) or (given and first.casefold() != given.split()[0].casefold()):
        return name
    return first


def first_names(con: sqlite3.Connection, ids) -> dict[int, str]:
    """first_name of each of these people, as the connection reads their names (wording.py)."""
    return {r["id"]: first_name(r) for r in con.execute(
        "SELECT id, name, given_name, surname FROM person WHERE id IN (SELECT value FROM json_each(?))",
        (json.dumps(list(ids)),))}


def set_name_parts(con: sqlite3.Connection, pid: int, given: str, surname: str, name_type: str) -> None:
    if name_type not in ("birth", "married", "aka"):
        raise Problem("Unknown kind of name.")
    con.execute("""UPDATE person SET given_name = ?, surname = ?, name_type = ?, names_checked = 1 WHERE id = ?""",
                (" ".join(given.split()) or None, " ".join(surname.split()) or None, name_type, pid))


def add_name(con: sqlite3.Connection, pid: int, name: str, name_type: str) -> str | None:
    """Another name: a maiden name, a nickname, a name someone was also known as. A birth name says something of the
    one they go by (_not_born_with): returns what kind of name that is now, or None when there is nothing to say."""
    name = " ".join(name.split())
    if name_type not in NAME_TYPES:
        raise Problem("Unknown kind of name.")
    if not name or len(name) > 120:
        raise Problem("Give the name.")
    given, surname = (name, None) if name_type == "nickname" else split_name(name)
    con.execute("""INSERT OR IGNORE INTO person_name(person_id, name, given_name, surname, type)
                   VALUES (?, ?, ?, ?, ?)""", (pid, name, given, surname, name_type))
    return _not_born_with(con, pid, name, surname or given) if name_type == "birth" else None


def _not_born_with(con: sqlite3.Connection, pid: int, born: str, born_surname: str) -> str | None:
    """The name someone goes by counts as their birth name until another is entered for them (nobody has two): then it
    is their married name, or one they are also known as (a man's, or one with the surname they were born with). One
    whose kind was said by hand, or on Names to check, stays as it is ("birth": two of them now, to be said). Returns
    the kind it is now, or None: the name entered is the one they go by, or that wasn't a birth name anyway."""
    row = con.execute("SELECT name, surname, sex, name_type, names_checked FROM person WHERE id = ?", (pid,)).fetchone()
    if row is None or row[3] != "birth" or " ".join(row[0].split()).lower() == born.lower():
        return None
    if row[4]:
        return "birth"
    married = row[1] and row[1].lower() != born_surname.lower() and row[2] != "male"
    kind = "married" if married else "aka"
    con.execute("UPDATE person SET name_type = ? WHERE id = ?", (kind, pid))
    return kind


def whole_name(con: sqlite3.Connection, pid: int, name: str, name_type: str) -> str | None:
    """What a birth or married name of one word may be short for: "Carter" is most likely a surname alone, and other
    names are kept whole (a family tree program reads a lone word as a first name), so the page offers someone's
    first names in front of it ("Emma Carter") to check, since they may have had others then. None for a nickname,
    a name of more words, or someone whose first names aren't known (a name of one word: Grandpa)."""
    if name_type not in ("birth", "married") or len(name.split()) != 1:
        return None
    row = con.execute("SELECT name, given_name, surname FROM person WHERE id = ?", (pid,)).fetchone()
    if row is None:
        return None
    given, surname = (row[1], row[2]) if row[1] else split_name(row[0])
    return f"{' '.join(given.split())} {name.strip()}" if given.strip() and surname else None


def other_names(con: sqlite3.Connection, pid: int) -> list[sqlite3.Row]:
    return con.execute("SELECT * FROM person_name WHERE person_id = ? ORDER BY type, name", (pid,)).fetchall()


def new_uid() -> str:
    return str(uuid.uuid4())


def births(con: sqlite3.Connection, pid: int | None = None) -> dict[int, str]:
    """person id -> their birth's sort date, to work out ages from: everyone's, or one person's. A birth known only as
    before or after a year gives no age."""
    return dict(con.execute(f"""SELECT person_id, sort_date FROM event WHERE tag = 'BIRT' AND sort_date IS NOT NULL
                                AND substr(coalesce(date, ''), 1, 4) NOT IN ('BEF ', 'AFT ')
                                {'' if pid is None else 'AND person_id = ?'}""", () if pid is None else (pid,)))


def ages(con: sqlite3.Connection, img, person_ids, born: dict[int, str] | None = None) -> dict[int, str]:
    """person id -> their age when the photo was taken, for the people in it, when its date is known (a camera date,
    or one set by hand: "0", or "0–1" when the date set spans a birthday). img: its taken_at, taken_at_source,
    date_from and date_to. born: their births' sort dates (births), if the caller has them already."""
    if not img["taken_at"] or img["taken_at_source"] == "mtime":
        return {}
    if born is None:
        born = births(con)
    if img["taken_at_source"] == "user" and img["date_from"] != img["date_to"]:
        first, last = date.fromisoformat(img["date_from"]), date.fromisoformat(img["date_to"])
        out = {}
        for pid in person_ids:
            a, b = age(born.get(pid), first), age(born.get(pid), last)
            if a and b:
                out[pid] = a if a == b else f"{a}–{b.removeprefix('about ')}"
            elif b:  # born during it
                out[pid] = "0"
        return out
    taken = date.fromisoformat(img["taken_at"][:10])
    return {pid: a for pid in person_ids if pid and (a := age(born.get(pid), taken))}


def say_age(age: str | None) -> str:
    """age() or one of ages(), in the viewer's language, to read only."""
    if not age or not age.startswith("about "):
        return age or ""
    return pgettext("an age", "about {age}").format(age=age.removeprefix("about "))


def age(birth_sort: str | None, on: date) -> str | None:
    """Someone's age on a day, from their birth's sort date: "11", or "about 11" when only the year (or the month,
    in that month) is known. None when unknown, or before they were born."""
    if not birth_sort:
        return None
    y = int(birth_sort[:4])
    if len(birth_sort) == 10:
        born = date.fromisoformat(birth_sort)
        years, exact = on.year - born.year - ((on.month, on.day) < (born.month, born.day)), True
    elif len(birth_sort) == 7:
        m = int(birth_sort[5:7])
        years, exact = on.year - y - (on.month < m), on.month != m
    else:
        years, exact = on.year - y, False
    if years < 0:
        return None
    return str(years) if exact else f"about {years}"
