"""A table of a family's own brought in (word_table.py, `lineagebox table`): each row finds its photo by a file's name
or a number; what would change is said first, and saved only when asked, as one change that Undo takes back; what
someone wrote here stays unless it is to be replaced. The names, places and words are made up."""
import csv
import zipfile
from pathlib import Path

import pytest

from lineagebox import (changes, cli, comments, dates, historical, i18n, imports, paper_cards, paper_search, places,
                        search, sheets, tagging, word_table, wording, xmp)
from lineagebox.ingest import ingest
from lineagebox.scan import scan
from tests.conftest import write_jpeg
from tests.test_wording import languages  # noqa: F401 (a fixture)

COLUMNS = r"""
sheet = "Список"

[columns]
file = "{Файл}"
number = "{Номер}"
caption = "{Описание}\nНа фото: {Кто}\nНадпись: {Надпись}"
"caption:en" = "{Description}\nIn the photo: {Who}"
"caption:ja" = "{説明}"
tags = ["{Тема}", "точность даты: {Точность}", "точность места: {Где точно}"]
date = ["{Дата}", "{Рассчитана по}", "{Дата в файле}"]
precision = "{Точность}"
spot = "{Точка}"
place = "{Место}"
"place:en" = "{Place}"
"place:ja" = "{場所}"

[precision]
day = "день"
month = "месяц"
year = "год"
decade = "десятилетие"
unknown = "неизвестно"

[dates]
'(\d{3}0)-е' = '\1s'
'около (\d{4})' = 'about \1'
'лето (\d{4})' = 'summer \1'
"""
HEAD = ["Номер", "Файл", "Описание", "Кто", "Надпись", "Description", "Who", "説明", "Тема", "Точность", "Где точно",
        "Дата", "Рассчитана по", "Дата в файле", "Точка", "Место", "Place", "場所"]
ROWS = [
    ["T-0001", "T-0001_лицо.jpg", "Пикник у озера", "Анна (слева)", "", "A picnic by the lake", "Anna (left)",
     "湖畔のピクニック", "Отдых", "год", "город (по вывеске)", "1932", "", "01.07.1932", "44.5, 11.25", "Озёрск",
     "Ozyorsk", "オジョルスク"],
    ["T-0002", "T-0002_лицо.jpg", "Портрет", "", "На память", "A portrait", "", "", "Портреты", "десятилетие",
     "неизвестно", "около 1948", "", "01.07.1948", "", ""],
    ["T-0003", "нет такого.jpg", "Дом", "", "", "", "", "", "", "десятилетие", "", "неизвестна", "виду снимка (1990-е)",
     "01.07.1995", "", ""],
    ["T-0004", "T-0004_лицо.jpg", "Без даты", "", "", "", "", "", "", "неизвестно", "", "неизвестна", "", "01.01.1905",
     "где-то", ""],
    ["T-0099", "", "Нет в библиотеке", "", "", "", "", "", "", "", "", "", "", "", "", ""],
]


def xlsx(path, rows, sheet="Список", raw=None):
    """A small workbook as Excel writes one: shared strings, no empty cells. raw: {(row, column): a cell's XML}."""
    strings, lines = [], []
    for r, row in enumerate(rows, 1):
        cells = []
        for c, text in enumerate(row):
            ref = f"{chr(65 + c)}{r}"
            if raw and (r, c) in raw:
                cells.append(raw[r, c].format(ref=ref))
            elif text:
                strings.append(text)
                cells.append(f'<c r="{ref}" t="s"><v>{len(strings) - 1}</v></c>')
        lines.append(f'<row r="{r}">{"".join(cells)}</row>')
    main = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
    rel = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("xl/workbook.xml", f'<workbook {main} xmlns:r="{rel}"><sheets><sheet name="Other" sheetId="1" '
                                      f'r:id="rId1"/><sheet name="{sheet}" sheetId="2" r:id="rId2"/></sheets>'
                                      '</workbook>')
        z.writestr("xl/_rels/workbook.xml.rels",
                   '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                   '<Relationship Id="rId1" Target="worksheets/sheet1.xml"/>'
                   '<Relationship Id="rId2" Target="/xl/worksheets/sheet2.xml"/></Relationships>')
        z.writestr("xl/worksheets/sheet1.xml", f"<worksheet {main}><sheetData/></worksheet>")
        z.writestr("xl/worksheets/sheet2.xml",
                   f'<worksheet {main}><sheetData>{"".join(lines)}</sheetData></worksheet>')
        z.writestr("xl/sharedStrings.xml", f"<sst {main}>" + "".join(
            f'<si><r><t>{s[:2]}</t></r><r><t xml:space="preserve">{s[2:]}</t></r>'
            '<rPh sb="0" eb="1"><t>読み</t></rPh></si>'
            for s in strings) + "</sst>")
        z.writestr("xl/styles.xml", f'<styleSheet {main}><numFmts><numFmt numFmtId="164" formatCode="[Red]0.00"/>'
                                    '<numFmt numFmtId="165" formatCode="yyyy\\-mm\\-dd"/></numFmts>'
                                    '<cellXfs><xf numFmtId="0"/><xf numFmtId="164"/><xf numFmtId="165"/></cellXfs>'
                                    '</styleSheet>')
    return path


@pytest.fixture
def archive(languages, con, cfg, library, tmp_path):  # noqa: F811
    """Three scans named as the table names them (one with a zero more), and the table with what says its columns."""
    for n, name in enumerate(("T-0001_лицо.jpg", "T-00002.jpg", "T-0004_лицо.jpg")):
        write_jpeg(library / "Scans" / name, size=(40 + n, 30), taken="1905:01:01 00:00:00")
    scan(con, cfg)
    ingest(con, cfg)
    (tmp_path / "columns.toml").write_text(COLUMNS, encoding="utf-8")
    ids = {r["path"].rpartition("/")[2]: r["image_id"] for r in con.execute("SELECT path, image_id FROM file")}
    return {"table": xlsx(tmp_path / "list.xlsx", [HEAD, *ROWS]), "one": ids["T-0001_лицо.jpg"],
            "two": ids["T-00002.jpg"], "four": ids["T-0004_лицо.jpg"],
            "columns": word_table.Columns.read(tmp_path / "columns.toml")}


def look(con, a, **how):
    return {r.called: r for r in word_table.look(con, a["table"], a["columns"], **how)}


def everything(con) -> dict:
    return {t: [tuple(r) for r in con.execute(f"SELECT * FROM {t} ORDER BY 1, 2")]
            for t in ("image", "comment", "wording", "tag", "image_tag", "image_place")}


def test_looking_says_what_each_row_does_and_changes_nothing(con, archive):
    before = everything(con)
    rows = look(con, archive)
    assert everything(con) == before
    one, two, four = rows["T-0001"], rows["T-0002"], rows["T-0004"]
    assert one.caption == "Пикник у озера\nНа фото: Анна (слева)"  # no line for the writing it has none of
    assert one.said == {"text:en": "A picnic by the lake\nIn the photo: Anna (left)", "text:ja": "湖畔のピクニック"}
    assert one.tags == ["отдых", "точность даты: год", "точность места: город"]  # not what is in brackets
    assert (one.date, one.place) == ("1932", (44.5, 11.25, "Озёрск"))
    assert one.said_place == {"name:en": "Ozyorsk", "name:ja": "オジョルスク"}
    assert (two.image_id, two.date) == (archive["two"], "about 1948")  # found by its number: T-0002 is T-00002.jpg
    assert (four.date, four.changes) == ("", ["caption", "tags", "date"])
    assert four.problems == ["place: 'где-то' isn't a latitude and a longitude"]
    assert rows["T-0099"].problems == rows["T-0003"].problems == ["no such photo here"]


def test_saving_it_is_one_change_that_undo_takes_back(con, archive):
    before = everything(con)
    change = word_table.save(con, list(look(con, archive).values()), "list.xlsx")
    one, two, four = archive["one"], archive["two"], archive["four"]
    assert comments.caption(con, two) == "Портрет\nНадпись: На память"
    caption_id = con.execute("SELECT id FROM comment WHERE image_id = ?", (one,)).fetchone()[0]
    assert wording.of(con, "caption", caption_id)["text"]["ja"] == "湖畔のピクニック"
    assert {t["name"] for t in tagging.for_image(con, two)} == {"портреты", "точность даты: десятилетие",
                                                                "точность места: неизвестно"}
    kept = {r["id"]: tuple(r)[1:] for r in con.execute("""SELECT id, date_text, date_from, date_to, taken_at_source
                                                          FROM image""")}
    assert kept[one] == ("1932", "1932-01-01", "1932-12-31", "user")
    assert kept[two][:3] == ("about 1948", "1947-01-01", "1949-12-31")
    assert con.execute("SELECT taken_at FROM image WHERE id = ?", (four,)).fetchone()[0] is None  # not 1905
    assert places.photo_place(con, one, con.execute("SELECT * FROM image WHERE id = ?", (one,)).fetchone())["label"] \
        == "Озёрск"
    assert wording.of(con, "place", "Озёрск")["name"]["ja"] == "オジョルスク"
    assert [r["id"] for r in search.query(con, "picnic lake")] == [one]  # found in either language
    assert [r["id"] for r in search.query(con, "пикник")] == [one]
    assert not [r for r in look(con, archive).values() if r.changes]  # again: nothing left to do
    changes.undo(con, change)
    assert everything(con) == before


def test_a_place_is_said_once_for_all_its_photos(con, archive, tmp_path):
    rows = [list(r) for r in ROWS]
    rows[1][14:] = ["44.6, 11.25", "Озёрск", "Ozyorsk", ""]             # the same place, said the same
    rows[3][14:] = ["44.7, 11.25", "Озёрск", "Lake Town", "オジョルスク"]  # and otherwise
    archive["table"] = xlsx(tmp_path / "again.xlsx", [HEAD, *rows])
    found = look(con, archive)
    assert found["T-0001"].said_place and not found["T-0002"].said_place and not found["T-0004"].said_place
    assert found["T-0002"].problems == []
    assert found["T-0004"].problems == ["place:en: 'Озёрск' is 'Ozyorsk' in row 2"]
    # said here already, it stays
    wording.save(con, "place", "Озёрск", {"name:en": "Lakeville"}, None)
    row = look(con, archive)["T-0001"]
    assert row.said_place == {"name:ja": "オジョルスク"} and row.kept == ["place:en"]
    assert look(con, archive, replace=True)["T-0001"].said_place["name:en"] == "Ozyorsk"


def test_what_someone_wrote_here_stays_unless_replaced(con, archive):
    one = archive["one"]
    comments.set_caption(con, one, "Our picnic", None)
    tagging.set_date(con, [one], "1931")
    tagging.add(con, [one], "отдых")
    tagging.remove(con, [one], "отдых")
    places.place_photo(con, one, 1.5, 2.5)
    con.commit()
    row = look(con, archive)["T-0001"]
    assert row.kept == ["caption", "tag taken off: отдых", "date", "place"]
    assert row.changes == ["tags"]  # nor the words in other languages, which say another caption
    row = look(con, archive, replace=True)["T-0001"]
    assert row.changes == ["caption", "other languages", "tags", "date", "place"]
    assert "отдых" not in row.tags
    word_table.save(con, [row], "list.xlsx")
    assert comments.caption(con, one).startswith("Пикник")


def test_the_table_goes_before_a_caption_from_the_photos_file(con, archive):
    one, two = archive["one"], archive["two"]
    long = "Picnic  by\nthe lake " * 30
    for image_id in (one, two):
        imports.bring_in(con, image_id, con.execute("SELECT * FROM image WHERE id = ?", (image_id,)).fetchone(),
                         [("xmp", xmp.Found(caption=long, keywords=["scan"], gps=(1.0, 2.0)), 1)])
    comments.set_caption(con, two, "Grandma, 1948", None)  # put right by someone since
    con.commit()
    rows = look(con, archive)
    assert rows["T-0001"].changes == ["caption", "other languages", "tags", "date", "place"]
    assert rows["T-0002"].kept == ["caption"]
    word_table.save(con, list(rows.values()), "list.xlsx")
    assert comments.caption(con, one).startswith("Пикник")
    assert "scan" in {t["name"] for t in tagging.for_image(con, one)}


PAPER_HEAD = "file,kind,title,title:ru,title:ja,caption,caption:ru,tags,date"


def papers_table(tmp_path, *rows) -> Path:
    path = tmp_path / "papers.csv"
    path.write_text("\n".join([PAPER_HEAD, *rows]), encoding="utf-8")
    return path


def test_a_documents_row_says_what_the_document_is(con, archive, tmp_path):
    one, two, four = archive["one"], archive["two"], archive["four"]
    historical.make(con, one, "Other", "T-0001", text="Dear Anna, it rained.")  # as the AI, or a PDF by itself, is one
    historical.add_pages(con, one, [four])
    con.commit()
    before = everything(con) | {"document": [tuple(r) for r in con.execute("SELECT * FROM document")]}
    table = papers_table(tmp_path, "T-0001_лицо.jpg,letter,Letter to Anna,Письмо Анне,アンナへの手紙,It rained.,Шёл дождь.,"
                                   "rain,3 June 1931",
                         "T-00002.jpg,Letter,A letter,,,Not a document yet,,mail,1932")
    paper, photo = look_plain(con, table)
    assert paper.changes == ["kind", "title", "caption", "other languages", "tags", "date"] and not paper.problems
    assert photo.problems == ["not a document here: say on its page that it is one"] and not photo.changes
    change = word_table.save(con, [paper, photo], "papers.csv")
    d = historical.get(con, one)
    assert (d["kind"], d["title"], d["summary"], d["written"], d["written_from"], d["source"]) == \
           ("Letter", "Letter to Anna", "It rained.", "3 June 1931", "1931-06-03", "user")
    assert wording.of(con, "paper", one) == {"title": {"": "Letter to Anna", "ru": "Письмо Анне", "ja": "アンナへの手紙"},
                                             "summary": {"": "It rained.", "ru": "Шёл дождь."}}
    assert comments.caption(con, one) is None and d["taken_at_source"] != "user"  # nor what a photo has
    assert [p["id"] for p in paper_search.query(con, "Анне")] == [one]
    assert len(historical.pages(con, one)) == 2 and historical.pages(con, one)[0]["text"] == "Dear Anna, it rained."
    paper_cards.keep(con, one, {"kind": "Recipe", "title": "Soup", "written": "1999", "summary": "Soup."}, "m")
    d = historical.get(con, one)
    assert (d["kind"], d["title"], d["summary"], d["written"]) == \
           ("Letter", "Letter to Anna", "It rained.", "3 June 1931")
    con.execute("UPDATE document SET places = NULL, card_model = NULL, card_version = NULL, card_at = NULL")
    con.commit()
    assert not look_plain(con, table)[0].changes  # again: nothing left to do
    changes.undo(con, change)
    assert everything(con) | {"document": [tuple(r) for r in con.execute("SELECT * FROM document")]} == before


def look_plain(con, table, **how):
    return word_table.look(con, table, word_table.Columns.read(None), **how)


def test_what_someone_said_of_a_document_stays_unless_replaced(con, archive, tmp_path):
    one = archive["one"]
    historical.mark(con, one, "Diary or journal", "Anna's diary")
    con.commit()
    table = papers_table(tmp_path, "T-0001_лицо.jpg,Letter,A letter,Письмо,,It rained.,,,1931")
    (row,) = look_plain(con, table)
    assert row.kept == ["kind", "title"] and row.changes == ["caption", "date"]  # those nobody said yet
    (row,) = look_plain(con, table, replace=True)
    assert row.kept == [] and row.changes == ["kind", "title", "caption", "other languages", "date"]
    word_table.save(con, [row], "papers.csv")
    assert historical.get(con, one)["title"] == "A letter"
    long = papers_table(tmp_path, f"T-0001_лицо.jpg,,,Письмо,,{'word ' * 300},,,")
    (row,) = look_plain(con, long)
    assert row.changes == [] and row.problems == [
        "title: only in other languages, so there is nothing to put them beside",
        "caption: a document's is at most 1000 characters"]


def test_a_kind_of_document_in_the_sites_languages(monkeypatch):
    monkeypatch.setattr(i18n, "installed", lambda: ("en", "ru"))  # as the site comes with them
    assert [word_table._kind(k) for k in ("письмо", "LETTER", "Визитка", "")] == ["Letter", "Letter", "Визитка", ""]


@pytest.mark.parametrize("said, precision, wanted", [
    ("около 1932", "", "около 1932"), ("01.07.1932", "год", "1932"), ("неизвестна", "неизвестно", None),
    ("about 1932", "", "about 1932")])
def test_when_a_document_was_written(con, archive, said, precision, wanted):
    historical.make(con, archive["one"], "Letter", "A letter")
    con.execute("UPDATE document SET written = 'June 1900', written_from = '1900-06-01', written_to = '1900-06-30'")
    row = word_table.Row(2, "T-0001", archive["one"])
    word_table._paper(con, row, historical.get(con, archive["one"]), archive["columns"],
                      {"Дата": said, "Точность": precision}, False)
    word_table.save(con, [row], "list.xlsx")
    d = historical.get(con, archive["one"])
    assert d["written"] == wanted and bool(d["written_from"]) == bool(wanted)


def test_two_rows_for_one_photo_and_two_photos_of_one_name(con, cfg, archive, library, tmp_path):
    write_jpeg(library / "Other" / "T-0004_лицо.jpg", size=(77, 30))
    scan(con, cfg)
    ingest(con, cfg)
    archive["table"] = xlsx(tmp_path / "twice.xlsx", [HEAD, ROWS[0], ROWS[0], ROWS[3]])
    rows = word_table.look(con, archive["table"], archive["columns"])
    assert [r.problems for r in rows] == [[], ["the same photo as row 2"], ["2 photos have this name"]]


@pytest.mark.parametrize("said, precision, wanted", [
    ("01.07.1932", "год", "1932"), ("15.05.1970", "месяц", "May 1970"), ("05.06.1990", "день", "Jun 5, 1990"),
    ("05.06.1990", "", "Jun 5, 1990"), ("01.07.1935", "десятилетие", "1930s"), ("лето 1996", "месяц", "summer 1996"),
    ("1930-е", "десятилетие", "1930s"), ("1932", "год (по письму)", "1932")])
def test_dates_as_the_table_says_them(con, archive, said, precision, wanted):
    row = word_table.Row(2, "T-0001", archive["one"])
    word_table._date(con, row, archive["columns"], {"Дата": said, "Точность": precision}, False)
    assert (row.date, row.problems) == (wanted, [])
    assert dates.photo_date(wanted).text == wanted


@pytest.mark.parametrize("worked_out, wanted", [
    ("виду снимка (1990-е)", "1990s"), ("письму (около 1970)", "about 1970"), ("виду снимка", "1980s")])
def test_a_date_said_in_another_column(con, archive, worked_out, wanted):
    row = word_table.Row(2, "T-0001", archive["one"])
    word_table._date(con, row, archive["columns"], {"Дата": "неизвестна", "Точность": "десятилетие", "Рассчитана по":
                                                    worked_out, "Дата в файле": "01.07.1985"}, False)
    assert (row.date, row.problems) == (wanted, [])


def test_a_date_that_cant_be_read_is_said(con, archive):
    row = word_table.Row(2, "T-0001", archive["one"])
    word_table._date(con, row, archive["columns"], {"Дата": "давно"}, False)
    word_table._date(con, row, archive["columns"], {"Дата": "1932", "Точность": "век"}, False)
    assert row.date is None and "Can't read the date 'давно'" in row.problems[0] and "'век'" in row.problems[1]


def test_a_workbooks_numbers_days_and_formulas(tmp_path):
    raw = {(2, 0): '<c r="{ref}" s="2"><v>11871</v></c>', (2, 1): '<c r="{ref}" s="1"><v>1932</v></c>',
           (2, 2): '<c r="{ref}"><v>44.619999999999997</v></c>', (2, 3): '<c r="{ref}" t="str"><f>A1</f><v>x</v></c>',
           (2, 4): '<c r="{ref}" t="inlineStr"><is><t>in line</t></is></c>',
           (2, 5): '<c r="{ref}" t="e"><v>#N/A</v></c>'}
    head = ["day", "year", "lat", "f", "i", "e", "", "day"]
    table = xlsx(tmp_path / "t.xlsx", [head, ["-"] * 6, [], ["last"]], raw=raw)
    names, rows = sheets.read(table, "Список")
    assert names == ["day", "year", "lat", "f", "i", "e"]
    assert rows == [(2, {"day": "1932-07-01", "year": "1932", "lat": "44.62", "f": "x", "i": "in line"}),
                    (4, {"day": "last"})]


def test_tables_and_columns_that_cant_be_used(con, archive, tmp_path):
    def why(call):
        with pytest.raises((word_table.Problem, sheets.Problem)) as e:
            call()
        return str(e.value)

    def columns(text):
        (tmp_path / "c.toml").write_text(text, encoding="utf-8")
        return word_table.Columns.read(tmp_path / "c.toml")

    (tmp_path / "no.xlsx").write_bytes(b"not a workbook")
    assert "isn't an Excel workbook" in why(lambda: sheets.read(tmp_path / "no.xlsx"))
    assert "It has: Other, Список" in why(lambda: sheets.read(archive["table"], "Листок"))
    assert "is empty" in why(lambda: sheets.read(archive["table"]))  # its first sheet
    (tmp_path / "old.csv").write_bytes("файл".encode("cp1251"))
    assert "isn't UTF-8" in why(lambda: sheets.read(tmp_path / "old.csv"))
    assert "no field 'titel'" in why(lambda: columns('[columns]\nfile = "{a}"\ntitel = "{b}"'))
    assert "a language this LineageBox doesn't have" in why(lambda: columns('[columns]\n"caption:ko" = "{a}"'))
    assert "which column has the photo's file name" in why(lambda: columns('[columns]\ncaption = "{a}"'))
    c = columns('sheet = "Список"\n[columns]\nfile = "{Фаил}"')
    assert "has no column 'Фаил'" in why(lambda: word_table.look(con, archive["table"], c))


def test_the_command_reads_a_plain_csv_and_saves_only_when_told(con, cfg, archive, tmp_path, monkeypatch, capsys):
    table = tmp_path / "plain.csv"
    table.write_text("file;caption;caption:ru;tags;date\nT-0001_лицо.jpg;A picnic;Пикник;lake; summer 1932\n",
                     encoding="utf-8-sig")
    monkeypatch.setattr(cli.config, "load", lambda path: cfg)
    cli.main(["table", str(table), "--report", str(tmp_path / "r.csv")])
    out = capsys.readouterr().out
    assert "1 rows, 1 of them photos here; 1 photos to change" in out and "nothing was changed" in out
    assert comments.caption(con, archive["one"]) is None
    with open(tmp_path / "r.csv", encoding="utf-8-sig", newline="") as f:
        (row,) = csv.DictReader(f)
    assert (row["caption"], row["caption in"], row["date"]) == ("A picnic", "ru", "summer 1932")
    cli.main(["table", str(table), "--save"])
    assert "saved, as one change" in capsys.readouterr().out
    assert comments.caption(con, archive["one"]) == "A picnic"
    cli.main(["table", str(table), "--save"])
    assert "nothing to change" in capsys.readouterr().out
    assert "ru" in i18n.installed()


def test_the_example_in_the_docs_can_be_used(languages, tmp_path):  # noqa: F811
    text = (Path(__file__).parent.parent / "docs" / "command-line.md").read_text(encoding="utf-8")
    (tmp_path / "columns.toml").write_text(text.partition("```toml\n")[2].partition("```")[0], encoding="utf-8")
    c = word_table.Columns.read(tmp_path / "columns.toml")
    assert c.precision["about a year"] == "year"
    assert c.dates[0][0].search("Около 1932").expand(c.dates[0][1]) == "about 1932"
    assert c.one("caption", {"Description": "The lake"}) == "The lake"
