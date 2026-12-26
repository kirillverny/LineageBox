"""The family's words in other languages (wording.py): a name, a caption, a tag, an album or a document said again in
another language is shown to whoever uses the site in it, and as it was written to everyone else; it is found by
search and by name boxes in any language; and changes, exports and one-language installs have it as it was written."""
import re

import pytest
from fastapi.testclient import TestClient

from lineagebox import accounts, comments, i18n, people, search, settings, wording
from lineagebox.web import app as webapp
from tests import family_fixture as fx
from tests.conftest import LAN
from tests.test_i18n import write_mo

APP = {"X-Requested-With": "lineagebox"}
RU = {"accept-language": "ru"}
JA = {"accept-language": "ja"}


@pytest.fixture
def languages(tmp_path, monkeypatch):
    """Russian and Japanese installed, with nothing of the site's own translated."""
    for lang, name in (("ru", "Русский"), ("ja", "日本語")):
        write_mo(tmp_path / "locale" / lang / "LC_MESSAGES" / "lineagebox.mo",
                 {"the name of this language, in this language\x04English": name})
    monkeypatch.setattr(i18n, "LOCALE", tmp_path / "locale")
    i18n.forget()
    yield
    i18n.forget()


@pytest.fixture
def fam(con, cfg, library):
    f = fx.build(con, cfg, library)
    p, photo = f["people"], f["photos"]["cora_bart.jpg"]
    comments.set_caption(con, photo, "At the picnic", None)
    con.execute("INSERT INTO tag(name) VALUES ('lake')")
    con.execute("INSERT INTO image_tag(image_id, tag_id, source) VALUES (?, last_insert_rowid(), 'user')", (photo,))
    con.commit()
    search.rebuild(con)
    f["photo"], f["cora"] = photo, p["Cora"]
    f["tag"] = con.execute("SELECT id FROM tag WHERE name = 'lake'").fetchone()[0]
    return f


@pytest.fixture
def home(languages, fam, cfg):
    return TestClient(webapp.create_app(cfg), client=LAN)


def post(c, url, body, status=200, **headers):
    r = c.post(url, json=body, headers={**APP, **headers})
    assert r.status_code == status, r.text
    return r.json()


def found(c, words, **headers) -> set[int]:
    page = c.get("/search", params={"q": words}, headers=headers).text
    return {int(i) for i in re.findall(r'href="/image/(\d+)', page)}


def test_a_name_is_shown_in_each_ones_language(home, fam, con):
    cora = fam["cora"]
    said = post(home, f"/api/people/{cora}/wording", {"name:ru": " Кора  Миллер ", "name:ja": "コーラ", "name:en": ""})
    assert said["undo"] and said["reload"]
    assert con.execute("SELECT name FROM person WHERE id = ?", (cora,)).fetchone()[0] == "Cora"  # as it was written
    for url in (f"/person/{cora}", "/people", f"/image/{fam['photo']}"):
        assert "Кора Миллер" in home.get(url, headers=RU).text, url
        assert "コーラ" in home.get(url, headers=JA).text, url
        english = home.get(url).text
        # but in the boxes that change them, only on her own page
        assert "Cora" in english and ("Кора" in english) == (url == f"/person/{cora}"), url
    assert "Bart" in home.get("/people", headers=RU).text  # nobody said his: as it was written
    page = home.get(f"/person/{cora}", headers=RU).text
    assert '<input name="name" value="Cora" required' in page  # renaming her changes what was written, not a wording
    assert 'name="name:ja" lang="ja" value="コーラ"' in page and "日本語" in page
    post(home, f"/api/people/{cora}/wording", {"name:ru": ""})  # emptied: taken away
    assert "Кора" not in home.get("/people", headers=RU).text


def test_a_caption_in_other_languages(home, fam, con):
    photo = fam["photo"]
    post(home, f"/api/images/{photo}/caption/wording", {"text:ru": "На пикнике"})
    russian, english = (home.get(f"/image/{photo}", headers=h).text for h in (RU, {}))
    assert '<p class="said">На пикнике</p>' in russian and '<p class="said">At the picnic</p>' in english
    assert ">At the picnic</textarea>" in russian  # the box of the caption itself
    # taken off, its wordings go with it; undone, both are back
    gone = post(home, f"/api/images/{photo}/caption", {"text": ""})
    assert con.execute("SELECT count(*) FROM wording").fetchone()[0] == 0
    post(home, f"/api/changes/{gone['undo']}/undo", {})
    assert "На пикнике" in home.get(f"/image/{photo}", headers=RU).text
    post(home, f"/api/images/{fam['photos']['rex.jpg']}/caption/wording", {"text:ru": "?"}, 404)  # it has no caption


def test_an_album_and_a_document_in_other_languages(home, fam, con):
    album = post(home, "/api/albums", {"name": "Summer", "about": "By the sea", "image_ids": [fam["photo"]]})["go"]
    post(home, f"/api{album.replace('album', 'albums')}/wording", {"name:ru": "Лето", "about:ru": "На море"})
    page = home.get(album, headers=RU).text
    assert "<h1>Лето</h1>" in page and '<p class="album-about">На море</p>' in page
    assert 'name="name" value="Summer"' in page and "Лето" in home.get("/albums", headers=RU).text
    assert "<h1>Summer</h1>" in home.get(album).text and "Лето" not in home.get("/albums").text
    assert home.get("/api/albums/names", headers=RU).json() == ["Лето"]
    # its name in another language is still that album
    post(home, "/api/albums/add", {"album": "Лето", "image_id": fam["photos"]["rex.jpg"]})
    assert con.execute("SELECT count(*) FROM album").fetchone()[0] == 1

    paper = fam["photos"]["rex.jpg"]
    post(home, f"/api/images/{paper}/document", {"kind": "Letter", "title": "To Nell"})
    post(home, f"/api/historical/{paper}/wording", {"title:ru": "Письмо Нелл", "summary:ru": "О доме"})
    page = home.get(f"/historical/{paper}", headers=RU).text
    assert "<h1>Письмо Нелл</h1>" in page and "О доме" in page and 'name="title" value="To Nell"' in page
    assert "<h1>To Nell</h1>" in home.get(f"/historical/{paper}").text


def test_a_tag_keeps_its_name_and_address(home, fam, con):
    photo = fam["photo"]
    post(home, f"/api/tags/{fam['tag']}/wording", {"name:ru": "Озеро"})
    page = home.get("/tag/lake", headers=RU).text
    assert "<h1>озеро</h1>" in page and 'name="tag" value="lake"' in page
    assert "<h1>lake</h1>" in home.get("/tag/lake").text
    assert 'href="/tag/lake"' in (page := home.get(f"/image/{photo}", headers=RU).text) and ">озеро</a>" in page
    assert ">озеро</span>" in home.get("/tags", params={"q": "озе"}, headers=RU).text
    assert "озеро" in home.get("/api/tags/names", headers=RU).json()
    other = fam["photos"]["rex.jpg"]
    post(home, f"/api/images/{other}/tags", {"tag": "озеро"})  # the same tag, not another one
    post(home, "/api/selection/tag", {"image_ids": [fam["photos"]["jim.jpg"]], "add_tag": "Озеро"})
    assert con.execute("SELECT count(*) FROM tag WHERE name = 'озеро'").fetchone()[0] == 0
    assert con.execute("SELECT count(*) FROM image_tag WHERE tag_id = ?", (fam["tag"],)).fetchone()[0] == 3


def test_tags_merged_keep_their_wordings(home, fam, con):
    post(home, f"/api/images/{fam['photo']}/tags", {"tag": "pond"})
    pond = con.execute("SELECT id FROM tag WHERE name = 'pond'").fetchone()[0]
    post(home, f"/api/tags/{fam['tag']}/wording", {"name:ru": "озеро"})
    post(home, f"/api/tags/{pond}/wording", {"name:ru": "пруд", "name:ja": "池"})
    kept = post(home, "/api/tags/rename", {"tag": "pond", "to": "озеро", "merge": True})  # by its Russian name
    assert wording.of(con, "tag", fam["tag"])["name"] == {"": "lake", "ru": "озеро", "ja": "池"}
    post(home, f"/api/changes/{kept['undo']}/undo", {})
    assert wording.of(con, "tag", pond)["name"] == {"": "pond", "ru": "пруд", "ja": "池"}
    assert wording.of(con, "tag", fam["tag"])["name"] == {"": "lake", "ru": "озеро"}


def test_search_finds_every_language_from_any(home, fam):
    photo = fam["photo"]
    post(home, f"/api/people/{fam['cora']}/wording", {"name:ru": "Кора Миллер"})
    post(home, f"/api/images/{photo}/caption/wording", {"text:ru": "Большой пикник"})
    post(home, f"/api/tags/{fam['tag']}/wording", {"name:ja": "みずうみ"})
    for words in ("Кора", "кора миллер", "Cora", "пикник", "picnic", "みずうみ", "lake"):
        for headers in ({}, RU, JA):
            assert photo in found(home, words, **headers), (words, headers)
    said = post(home, f"/api/images/{photo}/caption/wording", {"text:ru": "Ужин"})
    assert photo in found(home, "ужин") and photo not in found(home, "пикник")
    post(home, f"/api/changes/{said['undo']}/undo", {})  # and undone, by what it was
    assert photo in found(home, "пикник") and photo not in found(home, "ужин")


def test_a_name_typed_in_any_language_is_the_same_person(home, fam, con):
    cora, n = fam["cora"], con.execute("SELECT count(*) FROM person").fetchone()[0]
    post(home, f"/api/people/{cora}/wording", {"name:ru": "Кора"})
    assert people.existing_person_id(con, "Кора") == people.existing_person_id(con, "cora") == cora
    assert people.existing_person_id(con, "Кора", among={fam["people"]["Rex"]}) is None  # not whom a member can't see
    box = {p["id"]: p for p in home.get("/api/people/names", headers=RU).json()}
    assert box[cora]["name"] == "Кора" and "Cora" in box[cora]["also"]
    assert "Кора" in {p["id"]: p for p in home.get("/api/people/names").json()}[cora]["also"]
    other = fam["photos"]["scenery.jpg"]
    post(home, f"/api/images/{other}/people", {"name": "Кора", "name_id": cora}, **RU)
    post(home, f"/api/images/{fam['photos']['jim.jpg']}/people", {"name": "Кора"}, **RU)
    assert con.execute("SELECT count(*) FROM person").fetchone()[0] == n


def test_two_merged_keep_the_name_in_other_languages(home, fam, con):
    cora, zoe = fam["cora"], fam["people"]["Zoe"]
    post(home, f"/api/people/{zoe}/wording", {"name:ru": "Зоя", "name:ja": "ゾーイ"})
    post(home, f"/api/people/{cora}/wording", {"name:ru": "Кора"})
    post(home, f"/api/people/{zoe}/merge", {"into": cora})
    assert wording.of(con, "person", cora)["name"] == {"": "Cora", "ru": "Кора", "ja": "ゾーイ"}
    assert fam["photo"] in found(home, "ゾーイ")
    change = con.execute("SELECT max(id) FROM change_log").fetchone()[0]
    post(home, f"/api/changes/{change}/undo", {})
    assert wording.of(con, "person", zoe)["name"] == {"": "Zoe", "ru": "Зоя", "ja": "ゾーイ"}


def test_members_say_only_what_they_see(languages, fam, cfg, con):
    p = fam["people"]
    who = {"Sam": fx.account(con, p["Sam"], "sam@example.com", "admin"),
           "Cora": fx.account(con, p["Cora"], "cora@example.com")}
    settings.save(con, cfg, {"accounts_enabled": True})

    def signed_in(name):
        c = TestClient(webapp.create_app(cfg), client=LAN, follow_redirects=False)
        c.cookies.set(accounts.COOKIE, accounts.new_session(con, who[name]["id"], 30))
        return c
    admin, cora = signed_in("Sam"), signed_in("Cora")
    zed, secret = p["Zed"], fam["photos"]["zed.jpg"]
    post(admin, f"/api/people/{zed}/wording", {"name:ru": "Зедсекрет"})
    post(admin, f"/api/historical/{secret}/wording", {"title:ru": "Зедсекрет"})
    for url in ("/people", "/home", "/historical", "/tags", "/family", "/api/people/names"):
        assert "Зедсекрет" not in cora.get(url, headers=RU).text, url
    assert secret not in found(cora, "Зедсекрет", **RU)
    post(cora, f"/api/people/{zed}/wording", {"name:ru": "x"}, 404)
    post(cora, f"/api/historical/{secret}/wording", {"title:ru": "x"}, 404)
    post(cora, f"/api/images/{secret}/caption/wording", {"text:ru": "x"}, 404)
    post(cora, f"/api/tags/{fam['tag']}/wording", {"name:ru": "x"}, 404)  # as renaming one: an admin's
    album = post(admin, "/api/albums", {"name": "Sam's"})["go"].rsplit("/", 1)[1]
    post(cora, f"/api/albums/{album}/wording", {"name:ru": "x"}, 404)
    # what she sees she may say, and has it in her language
    post(cora, f"/api/people/{p['Bart']}/wording", {"name:ru": "Барт"})
    assert "Барт" in cora.get(f"/image/{fam['photo']}", headers=RU).text
    assert "Барт" in cora.get("/people", headers=RU).text and "Барт" not in cora.get("/people").text


def test_what_other_programs_get_is_as_it_was_written(home, fam):
    post(home, f"/api/people/{fam['cora']}/wording", {"name:ru": "Кора"})
    tree = home.get("/family/export", headers=RU).text
    assert "Cora" in tree and "Кора" not in tree


def test_only_words_and_languages_there_are(home, fam):
    url = f"/api/people/{fam['cora']}/wording"
    post(home, url, {"name:xx": "?"}, 400)
    post(home, url, {"sex:ru": "?"}, 400)
    post(home, url, {"name:ru": "x" * 3000}, 400)
    assert "undo" not in post(home, url, {"name:ru": ""})  # nothing changed


def test_with_one_language_pages_are_as_before(fam, cfg, tmp_path, monkeypatch):
    monkeypatch.setattr(i18n, "LOCALE", tmp_path / "locale")  # no translation installed
    i18n.forget()
    c = TestClient(webapp.create_app(cfg), client=LAN)
    for url in (f"/person/{fam['cora']}", f"/image/{fam['photo']}", "/tag/lake"):
        assert "In other languages" not in c.get(url).text and 'class="wordings"' not in c.get(url).text
    i18n.forget()
