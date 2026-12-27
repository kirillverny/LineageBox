"""The family's words in other languages (wording.py): a name, a caption, a tag, an album or a document said again in
another language is shown to whoever uses the site in it, and as it was written to everyone else; it is found by
search and by name boxes in any language; and changes, exports and one-language installs have it as it was written."""
import re

import pytest
from fastapi.testclient import TestClient

from lineagebox import accounts, comments, events, i18n, kin_words, people, search, settings, wording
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
    forget_languages()
    yield
    forget_languages()


def forget_languages():
    """The relationships' words too (kin_words.py), which the next test would else find untranslated."""
    i18n.forget()
    kin_words._words.cache_clear()
    kin_words._one_of.cache_clear()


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


def test_a_name_in_another_language_is_shortened_as_it_is_written(home, fam, con):
    cora = fam["cora"]
    con.execute("UPDATE person SET name = 'Cora Miller', given_name = 'Cora', surname = 'Miller' WHERE id = ?", (cora,))
    con.commit()
    post(home, f"/api/people/{cora}/wording", {"name:ru": "Кора Миллер", "name:ja": "三浦 花"})
    def called(headers):
        return re.search(r"\+ Add to (.*?)'s page", home.get(f"/person/{cora}", headers=headers).text)[1]
    # another language's name may have the surname first: whole
    assert [called(h) for h in ({}, RU, JA)] == ["Cora", "Кора Миллер", "三浦 花"]
    con.execute("UPDATE person SET name = 'Хак Пе Им', given_name = 'Хак Пе', surname = 'Им' WHERE id = ?", (cora,))
    con.commit()
    post(home, f"/api/people/{cora}/wording", {"name:ru": "Им Хак Пе"})
    assert called(RU) == "Хак Пе"  # the parts say which is the surname
    for url in (f"/home/person/{cora}", f"/person/{cora}"):
        assert "Им's" not in home.get(url, headers=RU).text


@pytest.mark.parametrize("name, given, surname, called", [
    ("Anna Van Dyke", "Anna", "Van Dyke", "Anna"), ("Dyke Anna Mae", "Anna Mae", "Dyke", "Anna Mae"),
    ("Grandpa", "Grandpa", None, "Grandpa"), ("Grandpa Joe", "Joseph", "Baker", "Grandpa Joe"),
    ("三浦 花", "花", "三浦", "花"), ("三浦花", "三浦花", None, "三浦花"), ("Rex", None, None, "Rex")])
def test_what_someone_is_called_for_short(name, given, surname, called):
    assert events.first_name({"name": name, "given_name": given, "surname": surname}) == called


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


def test_an_albums_own_caption_for_a_photo(home, fam, con):
    photo, rex = fam["photo"], fam["photos"]["rex.jpg"]
    album = post(home, "/api/albums", {"name": "Summer", "image_ids": [photo, rex]})["go"]
    api = f"/api{album.replace('album', 'albums')}"
    post(home, f"{api}/photos/{photo}/wording", {"caption:ru": "?"}, 404)  # the album says nothing of it yet
    post(home, f"{api}/caption", {"image_id": photo, "text": "Cora, just off the train"})
    post(home, f"{api}/photos/{photo}/wording", {"caption:ru": "Кора прямо с поезда"})
    post(home, f"{api}/wording", {"name:ru": "Лето"})  # the album's own words are apart from it
    page = home.get(album, headers=RU).text
    assert "<h1>Лето</h1>" in page and 'alt="Кора прямо с поезда"' in page
    assert 'name="text" value="Cora, just off the train"' in page  # the box of the caption itself
    assert page.count(f'data-api="{api}/photos/') == 1  # and a box for other languages where there is a caption
    assert 'alt="Cora, just off the train"' in home.get(album).text
    assert "Кора прямо" not in home.get(f"/image/{photo}", headers=RU).text  # the album's alone
    # taken off, or its photo taken out of the album, it goes in every language; undone, it is back
    for url, body in ((f"{api}/caption", {"image_id": photo, "text": ""}), (f"{api}/remove", {"image_ids": [photo]})):
        gone = post(home, url, body)
        assert "Кора прямо" not in home.get(album, headers=RU).text
        assert con.execute("SELECT count(*) FROM wording WHERE image_id IS NOT NULL").fetchone()[0] == 0
        post(home, f"/api/changes/{gone['undo']}/undo", {})
        assert 'alt="Кора прямо с поезда"' in home.get(album, headers=RU).text


def test_a_place_said_once_is_for_every_photo_there(home, fam, con):
    photo, rex, jim = (fam["photos"][n] for n in ("cora_bart.jpg", "rex.jpg", "jim.jpg"))
    post(home, f"/api/images/{photo}/place/wording", {"name:ru": "?"}, 404)  # nowhere yet
    post(home, "/api/selection/place", {"image_ids": [photo, rex], "lat": 44.5, "lon": 11.25, "name": "The cabin"})
    post(home, f"/api/images/{jim}/place", {"lat": 10.5, "lon": 11.25})
    post(home, f"/api/images/{jim}/place/wording", {"name:ru": "?"}, 404)  # a spot nobody named
    said = post(home, f"/api/images/{photo}/place/wording", {"name:ru": "Дача", "name:ja": "別荘"})
    for i in (photo, rex):
        assert '<p class="where-line">Дача</p>' in home.get(f"/image/{i}", headers=RU).text
        assert '<p class="where-line">The cabin</p>' in home.get(f"/image/{i}").text
    names = lambda **h: {p["name"] for p in home.get("/api/map", headers=h).json()["places"]}  # noqa: E731
    assert "別荘" in names(**JA) and "The cabin" not in names(**JA) and "The cabin" in names()
    # moving the pin sends the name back: as it was written, whatever language the map is in
    target = home.get("/api/places/target", params={"kind": "image", "id": photo}, headers=RU).json()
    assert target["called"] == target["label"] == "The cabin"
    # a folder put there by that name is called so too
    folder = con.execute("SELECT folder_id FROM file WHERE image_id = ?", (jim,)).fetchone()[0]
    post(home, f"/api/images/{jim}/place", {"clear": True})
    post(home, f"/api/folders/{folder}/place", {"lat": 44.5, "lon": 11.25, "name": "The cabin"})
    assert '<p class="where-line">Дача</p>' in home.get(f"/image/{jim}", headers=RU).text
    post(home, f"/api/changes/{said['undo']}/undo", {})
    assert '<p class="where-line">The cabin</p>' in home.get(f"/image/{photo}", headers=RU).text


def test_a_life_story_in_other_languages(home, fam, con):
    cora, zoe = fam["cora"], fam["people"]["Zoe"]
    url = f"/api/people/{cora}/story"
    post(home, f"{url}/wording", {"biography:ru": "?"}, 404)  # there is none yet
    post(home, url, {"biography": "Born by the sea.\n\nShe sang."})
    post(home, f"{url}/wording", {"biography:ru": "Родилась у моря.\r\n\r\nПела."})
    page = home.get(f"/person/{cora}", headers=RU).text
    assert '<div class="story-text">Родилась у моря.\n\nПела.</div>' in page
    assert ">Born by the sea.\n\nShe sang.</textarea>" in page  # the box of the story itself
    assert '<div class="story-text">Born by the sea.' in home.get(f"/person/{cora}").text
    # it is no name of hers, wherever names are looked for
    assert people.existing_person_id(con, "Пела") is None and fam["photo"] not in found(home, "Пела")
    assert "Пела" not in home.get("/api/people/names").text
    # merged into someone with a story of their own, theirs stays, with nothing of hers beside it
    post(home, f"/api/people/{zoe}/story", {"biography": "Zoe's"})
    post(home, f"/api/people/{cora}/merge", {"into": zoe})
    assert wording.of(con, "person", zoe)["biography"] == {"": "Zoe's"}
    post(home, f"/api/changes/{con.execute('SELECT max(id) FROM change_log').fetchone()[0]}/undo", {})
    assert wording.of(con, "person", cora)["biography"]["ru"] == "Родилась у моря.\n\nПела."
    gone = post(home, url, {"biography": ""})  # taken away, it goes in every language
    assert "Пела" not in home.get(f"/person/{cora}", headers=RU).text
    post(home, f"/api/changes/{gone['undo']}/undo", {})
    assert "Пела" in home.get(f"/person/{cora}", headers=RU).text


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
    # a place's name, and an album's caption, only with a photo of theirs she sees
    post(admin, f"/api/images/{secret}/place", {"lat": 44.5, "lon": 11.25, "name": "Zed's"})
    post(admin, f"/api/images/{secret}/place/wording", {"name:ru": "Зедсекрет"})
    post(admin, f"/api/albums/{album}/caption", {"image_id": secret, "text": "Zed"}, 400)  # not in it
    post(admin, "/api/albums/add", {"album": "Sam's", "image_ids": [secret, fam["photo"]]})
    post(admin, f"/api/albums/{album}/caption", {"image_id": secret, "text": "Zed"})
    post(admin, f"/api/albums/{album}/photos/{secret}/wording", {"caption:ru": "Зедсекрет"})
    post(cora, f"/api/images/{secret}/place/wording", {"name:ru": "x"}, 404)
    post(cora, f"/api/albums/{album}/photos/{fam['photo']}/wording", {"caption:ru": "x"}, 404)
    for url in ("/api/map", "/map", "/albums"):
        assert "Зедсекрет" not in cora.get(url, headers=RU).text, url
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
