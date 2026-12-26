"""Scans of the backs of photos: attached on a photo's page, shown when the photo is turned over, changed and taken away
by whoever attached them (or an admin), undone, tidied away, backed up and exported; and a back the scanner saved beside
its front, which its page turns over to as well."""
import dataclasses
import io
import json
import zipfile
from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from lineagebox import access, accounts, back_scans, backup, export, settings
from lineagebox.ingest import ingest
from lineagebox.scan import scan
from lineagebox.web import app as webapp
from tests import family_fixture as fx
from tests.browser import answering, chromium  # noqa: F401  (chromium is a fixture)
from tests.conftest import LAN

APP = {"X-Requested-With": "lineagebox"}


def back(kind="JPEG", color="ivory", size=(60, 40)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", size, color).save(buf, kind)
    return buf.getvalue()


def attach(client, image_id, data=None, name="back.jpg"):
    return client.post(f"/api/back-scans?image={image_id}&name={name}", content=back() if data is None else data,
                       headers=APP)


def files(cfg):
    return sorted(p.name for p in back_scans.folder(cfg).glob("*/*") if p.parent.name != back_scans.SET_ASIDE)


@pytest.fixture
def photo(con, cfg, library):
    scan(con, cfg)
    ingest(con, cfg, show_progress=False)
    return con.execute("SELECT id FROM image WHERE error IS NULL ORDER BY id LIMIT 1").fetchone()[0]


@pytest.fixture
def home(cfg, photo):
    return TestClient(webapp.create_app(cfg), client=LAN)


def test_a_photo_with_its_back_turns_over(cfg, con, photo, home):
    page = home.get(f"/image/{photo}").text
    assert "data-turn-over" not in page and "no scan of it yet" in page
    tiff = back("TIFF")
    r = attach(home, photo, tiff, "My back.TIF")
    assert r.status_code == 200, r.text
    scan_id = r.json()["id"]
    page = home.get(f"/image/{photo}").text
    assert "data-turn-over" in page and f'src="/back-scan/{scan_id}"' in page and "no scan of it yet" not in page
    shown = home.get(f"/back-scan/{scan_id}")  # a browser can't draw a TIFF: it gets a JPEG
    assert shown.headers["content-type"] == "image/jpeg" and Image.open(io.BytesIO(shown.content)).format == "JPEG"
    kept = home.get(f"/back-scan/{scan_id}/original")
    assert kept.content == tiff and kept.headers["content-type"] == "image/tiff"  # as it was sent
    # it is in the data folder, and no photo of the library
    assert len(files(cfg)) == 1 and con.execute("SELECT count(*) FROM file WHERE path LIKE '%back%'").fetchone()[0] == 0
    # its preview gone (a catalog put back from a backup): made again from the scan
    cfg.preview_path(con.execute("SELECT sha256 FROM back_scan").fetchone()[0]).unlink()
    assert home.get(f"/back-scan/{scan_id}").status_code == 200


def test_what_is_not_a_picture_is_refused_and_leaves_nothing(cfg, con, photo, home, monkeypatch):
    r = attach(home, photo, b"<html>no</html>")
    assert r.status_code == 400 and "back.jpg isn't a JPG file" in r.text
    assert attach(home, photo, b"%PDF-1.7", "back.pdf").status_code == 400
    r = attach(home, photo, back()[:300] + b"\xff" * 300)  # starts as a JPEG, and is damaged
    assert r.status_code == 400 and "can't be opened" in r.text
    assert attach(home, photo, b"").status_code == 400
    assert attach(home, 99999).status_code == 404
    monkeypatch.setattr(back_scans, "MOST_MB", 0)
    assert attach(home, photo).status_code == 413
    assert con.execute("SELECT count(*) FROM back_scan").fetchone()[0] == 0
    assert [p for p in back_scans.folder(cfg).rglob("*") if p.is_file()] == []


def test_only_a_photo_has_a_back(cfg, con, photo, home):
    con.execute("UPDATE image SET media = 'video' WHERE id = ?", (photo,))
    con.commit()
    assert attach(home, photo).status_code == 400
    assert "no scan of it yet" not in home.get(f"/image/{photo}").text


def test_another_in_its_place_and_taken_away_are_undone_and_tidied_away(cfg, con, photo, home):
    undo = lambda r: home.post(f"/api/changes/{r.json()['undo']}/undo-own", headers=APP).status_code  # noqa: E731
    now = lambda: (back_scans.of(con, photo) or {"id": None})["id"]  # noqa: E731
    first = attach(home, photo).json()["id"]
    second = attach(home, photo, back(color="white"))
    assert now() == second.json()["id"] != first and home.get(f"/back-scan/{first}").status_code == 404
    assert undo(second) == 200 and now() == first
    gone = home.post(f"/api/back-scans/{first}/remove", headers=APP)
    assert gone.status_code == 200 and now() is None and "data-turn-over" not in home.get(f"/image/{photo}").text
    assert undo(gone) == 200 and now() == first

    # taken away for good a month later; the one whose attaching was undone is set aside, never deleted
    home.post(f"/api/back-scans/{first}/remove", headers=APP)
    assert len(files(cfg)) == 2 and back_scans.purge(con, cfg) == 0
    assert back_scans.purge(con, cfg, now=datetime.now() + timedelta(days=back_scans.KEEP_REMOVED_DAYS + 2)) == 2
    assert files(cfg) == [] and len(list((back_scans.folder(cfg) / back_scans.SET_ASIDE).iterdir())) == 1
    assert con.execute("SELECT count(*) FROM back_scan").fetchone()[0] == 0


def test_a_back_the_scanner_saved_turns_over_too(cfg, con, photo, home):
    """One found by its name (photo_backs.py), once it is seen to be a back; one attached by hand goes before it."""
    other = con.execute("SELECT id, sha256 FROM image WHERE error IS NULL AND id != ? ORDER BY id", (photo,)).fetchone()
    con.execute("INSERT INTO photo_back(front_id, back_id, found_at) VALUES (?, ?, '2026-01-01')", (photo, other["id"]))
    con.execute("INSERT INTO back_reading(image_id, version, read_at, paper) VALUES (?, 1, '2026-01-01', 0.5)",
                (other["id"],))
    con.commit()
    assert back_scans.other_side(con, photo) is None  # a photo of its own, named like a back
    con.execute("UPDATE back_reading SET paper = 0.99")
    con.commit()
    page = home.get(f"/image/{photo}").text
    assert "data-turn-over" in page and f'src="/p/{other["sha256"]}"' in page and "data-back-pick" not in page
    scan_id = attach(home, photo).json()["id"]
    assert back_scans.other_side(con, photo)["src"] == f"/back-scan/{scan_id}"


def test_backs_are_backed_up_and_exported(cfg, con, photo, home, tmp_path):
    attach(home, photo, back(color="white"))
    attach(home, photo)
    backup.make(con, cfg)
    beside = backup.folder(cfg) / "backs"
    assert sorted(p.name for p in beside.glob("*/*")) == files(cfg)
    export.write(con, cfg, tmp_path / "all.zip")
    with zipfile.ZipFile(tmp_path / "all.zip") as z:
        photos = json.loads(z.read(export.PHOTOS))["photos"]
        [record] = [p["back"] for p in photos if "back" in p]
        assert z.read(f"backs/{record['file']}") == back()
        assert [n for n in z.namelist() if n.startswith("backs/")] == [f"backs/{record['file']}"]


def test_who_may_change_a_back(cfg, con, library):
    fam = fx.build(con, cfg, library)
    who = {name: accounts.add(con, f"{name.lower()}@example.com", fam["people"][name], role)
           for name, role in (("Cora", "member"), ("Tina", "member"), ("Sam", "admin"))}
    settings.save(con, cfg, {"accounts_enabled": True})
    con.commit()
    app = webapp.create_app(cfg)

    def as_(name):
        c = TestClient(app, client=LAN)
        c.cookies.set(accounts.COOKIE, accounts.new_session(con, who[name], 30))
        return c
    cora, tina, sam = as_("Cora"), as_("Tina"), as_("Sam")
    both = next(i for i in fam["photos"].values()
                if cora.get(f"/image/{i}").status_code == tina.get(f"/image/{i}").status_code == 200)
    scan_id = attach(cora, both).json()["id"]
    assert tina.get(f"/back-scan/{scan_id}").status_code == 200  # whoever sees the photo sees its back
    page = tina.get(f"/image/{both}").text
    assert "data-turn-over" in page and f"/api/back-scans/{scan_id}/remove" not in page
    assert attach(tina, both).status_code == 403
    assert tina.post(f"/api/back-scans/{scan_id}/remove", headers=APP).status_code == 403
    assert "Pick another scan" in cora.get(f"/image/{both}").text
    assert attach(sam, both).status_code == 200


def test_turning_a_photo_over_in_a_browser(chromium, cfg, con, library, tmp_path):  # noqa: F811
    photo = fx.build(con, cfg, library)["photos"]["cora_bart.jpg"]
    (tmp_path / "back.png").write_bytes(back("PNG"))
    shown = lambda side: page.locator(f"[data-{side}]").get_attribute("aria-hidden")  # noqa: E731
    wrong = []
    page = chromium.new_page()
    page.on("pageerror", lambda e: wrong.append(str(e)))
    with answering(webapp.create_app(cfg)) as site:
        page.goto(f"{site}/image/{photo}")
        page.locator("#back summary").click()
        page.set_input_files("[data-back-pick]", tmp_path / "back.png")
        page.locator("[data-turn-over]").wait_for()
        assert page.locator("[data-face-boxes]").is_visible() and shown("other-side") == "true"
        page.locator("[data-turn-over]").click()
        assert (shown("photo"), shown("other-side")) == ("true", "false")
        assert not page.locator("[data-face-boxes]").is_visible()
        page.keyboard.press("b")
        assert (shown("photo"), shown("other-side")) == ("false", "true")
        assert page.locator("[data-face-boxes]").is_visible()
        page.goto("about:blank")
    page.close()
    assert wrong == []


def test_backs_named_as_such_are_shown_through_their_fronts(cfg, con, library, tmp_path):
    folder = library / "Album"
    folder.mkdir()
    for n, name in enumerate(("Farm_front.jpg", "Farm_BACK.jpg", "Lake.jpg", "Lake_back.png", "Lone_back.jpg",
                              "Farm_2.jpg")):
        Image.new("RGB", (60, 40), (n * 40, 90, 200 - n * 30)).save(folder / name)
    cfg = dataclasses.replace(cfg, back_ending="_back", front_ending="_front")

    def look(cfg):
        scan(con, cfg)
        ingest(con, cfg, show_progress=False)
        return {r["name"]: (r["id"], r["back_of"]) for r in con.execute(
            "SELECT i.id, i.back_of, replace(f.path, 'lib/Album/', '') AS name FROM file f JOIN image i "
            "ON i.id = f.image_id WHERE f.path LIKE 'lib/Album/%' AND NOT f.missing")}
    look(dataclasses.replace(cfg, back_ending=""))
    assert con.execute("SELECT count(*) FROM image WHERE back_of IS NOT NULL").fetchone()[0] == 0  # nobody asked for it
    now = look(cfg)
    assert {name: of for name, (_, of) in now.items() if of} == {
        "Farm_BACK.jpg": now["Farm_front.jpg"][0], "Lake_back.png": now["Lake.jpg"][0]}
    client = TestClient(webapp.create_app(cfg), client=LAN)
    album = con.execute("SELECT id FROM folder WHERE path = 'lib/Album'").fetchone()[0]
    page = client.get(f"/folder/{album}").text
    assert all((f'/image/{i}"' in page or f"/image/{i}?" in page) == (of is None) for i, of in now.values())
    front, the_back = now["Farm_front.jpg"][0], now["Farm_BACK.jpg"][0]
    page = client.get(f"/image/{front}").text
    assert "data-turn-over" in page and f'href="/image/{the_back}"' in page
    assert f'href="/image/{front}"' in client.get(f"/image/{the_back}").text
    assert back_scans.pair(con, cfg) == 0  # nothing new: nothing written
    (folder / "Farm_front.jpg").unlink()  # its front gone from beside it, it is a photo of its own again
    now = look(cfg)
    assert now["Farm_BACK.jpg"][1] is None and now["Lake_back.png"][1]
    assert {of for _, of in look(dataclasses.replace(cfg, back_ending="")).values()} == {None}


def test_several_endings_and_fronts_without_one(cfg, con, library):
    (library / "Album").mkdir()
    for n, name in enumerate(("P-1.jpg", "P-1_b.jpg", "Q_лицо.jpg", "Q_оборот.jpg", "R-1.jpg", "R-1_оборот.jpg")):
        Image.new("RGB", (60, 40), (n * 40, 90, 200 - n * 30)).save(library / "Album" / name)
    scan(con, cfg)

    def backs(back_ending, front_ending):
        ingest(con, dataclasses.replace(cfg, back_ending=back_ending, front_ending=front_ending), show_progress=False)
        return {r[0].rpartition("/")[2]: r[1].rpartition("/")[2] for r in con.execute(
            "SELECT b.path, f.path FROM image i JOIN file b ON b.image_id = i.id "
            "JOIN file f ON f.image_id = i.back_of")}
    assert backs("_b", "") == {"P-1_b.jpg": "P-1.jpg"}
    assert backs("_b, _оборот", "_лицо") == {"P-1_b.jpg": "P-1.jpg", "Q_оборот.jpg": "Q_лицо.jpg",
                                             "R-1_оборот.jpg": "R-1.jpg"}


def test_the_ends_of_names_are_checked_as_they_are_saved(cfg, con):
    settings.save(con, cfg, {"back_ending": " _оборот ", "front_ending": "_лицо"})
    now = settings.current(con, cfg)
    assert (now.back_ending, now.front_ending) == ("_оборот", "_лицо")
    assert settings.save(con, cfg, {"back_ending": "_b,, _оборот"}).back_ending == "_b, _оборот"
    for wrong in ("_back.jpg", "backs/x", "x" * 41):
        with pytest.raises(settings.Invalid):
            settings.save(con, cfg, {"back_ending": wrong})


def test_whoever_sees_a_front_sees_its_back(cfg, con, library):
    """Its back is hidden with it, and otherwise seen with it, though nobody is named on a back."""
    fam = fx.build(con, cfg, library)
    front, the_back = fam["photos"]["cora_bart.jpg"], fam["photos"]["rex.jpg"]
    con.execute("DELETE FROM face WHERE image_id = ?", (the_back,))
    con.execute("DELETE FROM image_person WHERE image_id = ?", (the_back,))
    con.execute("UPDATE image SET back_of = ? WHERE id = ?", (front, the_back))
    con.commit()
    cora = accounts.add(con, "cora@example.com", fam["people"]["Cora"], "member")

    def sees():
        return access.compute(con, dict(con.execute("SELECT * FROM account WHERE id = ?", (cora,)).fetchone())).images
    assert {front, the_back} <= sees()
    con.execute("UPDATE image SET hidden = 1 WHERE id = ?", (front,))
    con.commit()
    assert not {front, the_back} & sees()
