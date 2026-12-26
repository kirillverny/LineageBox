"""Scans of the backs of photos: on a photo's page someone attaches a picture of the back of the print, and the photo
turns over to show it, as the print does in the hand (app.js, data-turn-over).

The scan is not a photo of the library: it is in no grid, search or count. It is kept as it was sent, in the data
folder's backs/ (never on the photo share), as recorded stories are (stories.py), and the nightly backup copies it
beside the catalog's copy (backup.py). What is shown is a preview, a JPEG browsers can draw whatever kind the scan is
(TIFF, HEIC), kept with the photos' previews and made again from the scan when it is gone.

Anyone who sees the photo sees its back, and may attach one when it has none; whoever attached it, or an admin, may put
another in its place or take it away. Taking one away only hides it (removed_at), so Undo (changes.py) can bring it
back; KEEP_REMOVED_DAYS later the worker deletes it and its file for good (purge).

A back may be in the library already, as a file of its own beside its front. Named the way Settings → Folders → Backs of
prints says (Name_front.jpg and Name_back.jpg), pair() points it at its front (image.back_of): the front turns over to
it, and catalog.VISIBLE leaves it out of every grid, count and search, as a Live Photo's clip (live.py). The backs of an
Epson FastFoto (photo_backs.py) stay photos of their own, for Cleanup to read; their fronts turn over to them too. One
attached by hand goes before either.
"""
import hashlib
import os
import secrets
import sqlite3
import unicodedata
from datetime import datetime, timedelta
from pathlib import Path

from lineagebox import clock, errors, media, photo_backs, tools
from lineagebox.catalog import ON_SHARE, ORIGIN, VISIBLE
from lineagebox.comments import may_change  # noqa: F401 (whoever attached a scan, or an admin: as a comment)
from lineagebox.config import Config

MOST_MB = 200            # a letter-size back at 600 dpi, as a TIFF, is about 100 MB
KEEP_REMOVED_DAYS = 30   # a scan taken away can be brought back (Undo) this long
LEFT_OVER = timedelta(days=1)  # a file no scan refers to, this old, is set aside (newer: one being attached just now)
FOLDER = "backs"
SET_ASIDE = "set-aside"  # files no scan refers to, kept out of the way (never deleted by LineageBox)
KINDS = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".tif": "image/tiff", ".tiff": "image/tiff",
         ".heic": "image/heic", ".heif": "image/heif"}  # what scanners and phones save, and what each is sent back as


class Problem(errors.Problem):
    """A scan that can't be attached; the message is shown to whoever sent it."""


def folder(cfg: Config) -> Path:
    return cfg.data_dir / FOLDER


def path_of(cfg: Config, row) -> Path:
    return folder(cfg) / row["file"]


def get(con: sqlite3.Connection, scan_id: int) -> sqlite3.Row | None:
    """A scan that is there (not taken away); on a member's connection, only the back of a photo they see."""
    return con.execute("SELECT * FROM back_scan WHERE id = ? AND removed_at IS NULL", (scan_id,)).fetchone()


def of(con: sqlite3.Connection, image_id: int) -> sqlite3.Row | None:
    """The scan attached as a photo's back (the last one, should an Undo have brought back one before it)."""
    return con.execute("""SELECT * FROM back_scan WHERE image_id = ? AND removed_at IS NULL
                          ORDER BY id DESC LIMIT 1""", (image_id,)).fetchone()


def other_side(con: sqlite3.Connection, image_id: int) -> dict | None:
    """What a photo's page shows when the photo is turned over: {"src": the picture's address, "scan": the scan
    attached by hand, or None for a back that is a photo beside its front, "id"}. None when it has no back to show. On a
    member's connection, a back beside its front only when they may open it as a photo too, as its link on the page."""
    if (scan := of(con, image_id)) is not None:
        return {"src": f"/back-scan/{scan['id']}", "scan": scan, "id": None}
    found = con.execute(f"SELECT i.id, i.sha256 FROM image i WHERE i.back_of = ? AND {ON_SHARE} ORDER BY i.id",
                        (image_id,)).fetchone() or con.execute(f"""
                            SELECT i.id, i.sha256 FROM photo_back p JOIN back_reading r ON r.image_id = p.back_id
                            JOIN image i ON i.id = p.back_id
                            WHERE p.front_id = ? AND r.paper >= ? AND {VISIBLE}""",
                        (image_id, photo_backs.PAPER)).fetchone()
    return {"src": f"/p/{found['sha256']}", "scan": None, "id": found["id"]} if found else None


def _name(path: str) -> str:
    """A file's name without its extension, for comparing: in one case, and its accents one way (a Mac's differ)."""
    return unicodedata.normalize("NFC", os.path.splitext(path.rpartition("/")[2])[0]).casefold()


def pair(con: sqlite3.Connection, cfg: Config) -> int:
    """Point each photo whose file is named as a back (cfg.back_ending, or several with commas) at the photo of the
    same name beside it, with cfg.front_ending or without an ending, in the folder they came from; and let go of those
    that no longer are one: the front gone from beside it, or the endings changed on the Settings page. Returns how
    many changed."""
    endings, front_endings = ([_name(e.strip()) for e in text.split(",") if e.strip()]
                              for text in (cfg.back_ending, cfg.front_ending))
    now = dict(con.execute("SELECT id, back_of FROM image WHERE back_of IS NOT NULL").fetchall())
    found: dict[int, int] = {}
    if endings:
        photos = {}  # (folder, name) -> the photo
        for r in con.execute(f"""SELECT f.image_id, f.path, {ORIGIN} AS folder FROM file f
                                 JOIN image i ON i.id = f.image_id
                                 WHERE NOT f.missing AND i.media = 'photo' AND i.error IS NULL
                                 AND i.page_of IS NULL ORDER BY f.path"""):
            photos.setdefault((r["folder"], _name(r["path"])), r["image_id"])
        backs = {key: image_id for key, image_id in photos.items() if key[1].endswith(tuple(endings))}
        taken = set(backs.values())  # a back is no front
        for (folder_id, name), image_id in backs.items():
            stem = name.removesuffix(max((e for e in endings if name.endswith(e)), key=len))
            beside = (photos.get((folder_id, stem + e)) for e in (*front_endings, ""))
            if (front := next((i for i in beside if i is not None and i not in taken), None)) is not None:
                found.setdefault(image_id, front)
    changes = [(found.get(i), i) for i in sorted(now.keys() | found.keys()) if found.get(i) != now.get(i)]
    if not changes:
        return 0
    try:
        con.executemany("UPDATE image SET back_of = ? WHERE id = ?", changes)
        # out of the People page's groups of unnamed faces, as a Live Photo's clip is (live.pair)
        con.executemany("UPDATE face SET cluster_id = NULL WHERE image_id = ?", ((i,) for front, i in changes if front))
        con.commit()
    except sqlite3.OperationalError as e:  # the catalog busy: they are paired on the next pass
        con.rollback()
        if "locked" not in str(e):
            raise
        return 0
    return len(changes)


def attach(con: sqlite3.Connection, cfg: Config, image_id: int, received: Path, account_id: int | None) -> int:
    """Keep the file received (in folder(cfg), whole and on the disk: uploads.receive) as the back of a photo, in place
    of the one it had. The file is put under its name first, then the row is written (the caller's tracked change); a
    file whose row never comes is set aside later (purge). Returns its id. Doesn't commit."""
    data = received.read_bytes()
    sha = hashlib.sha256(data).hexdigest()
    _make_preview(cfg, sha, data, received.suffix)
    name = secrets.token_hex(16)
    rel = f"{name[:2]}/{name}{received.suffix.lower()}"
    target = folder(cfg) / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    os.replace(received, target)
    for made in (target.parent, folder(cfg), cfg.data_dir):
        tools.sync_folder(made)
    remove(con, image_id)
    return con.execute("""INSERT INTO main.back_scan(image_id, file, sha256, bytes, account_id, at)
                          VALUES (?, ?, ?, ?, ?, ?)""",
                       (image_id, rel, sha, len(data), account_id, clock.now())).lastrowid


def remove(con: sqlite3.Connection, image_id: int) -> None:
    """Take a photo's back away: hidden at once, deleted for good after KEEP_REMOVED_DAYS (purge). Doesn't commit."""
    con.execute("UPDATE main.back_scan SET removed_at = ? WHERE image_id = ? AND removed_at IS NULL",
                (clock.now(), image_id))


def _make_preview(cfg: Config, sha: str, data: bytes, ext: str) -> None:
    try:
        picture = media.decode(data, ext, cfg.preview_size).image
    except Exception as e:  # whatever a broken or hostile file makes a decoder raise (as ingest.py takes it)
        raise Problem("That file can't be opened as a picture: it may be damaged. Try saving the scan as a JPEG.") from e
    media.atomic_save(picture, cfg.preview_path(sha), "JPEG", quality=85)


def preview(cfg: Config, row) -> Path | None:
    """The picture of a scan browsers can draw, made again when it is gone (a catalog put back from a backup). None
    when the scan's own file is gone too."""
    path = cfg.preview_path(row["sha256"])
    if not path.is_file():
        try:
            _make_preview(cfg, row["sha256"], path_of(cfg, row).read_bytes(), path_of(cfg, row).suffix)
        except (OSError, Problem):
            return None
    return path


def purge(con: sqlite3.Connection, cfg: Config, now: datetime | None = None) -> int:
    """Delete for good the scans taken away KEEP_REMOVED_DAYS ago, with their files. A file no scan refers to is never
    deleted, only moved into backs/SET_ASIDE once it is a day old: it may have been attached after a catalog put back
    from an older backup (as stories.purge). Returns how many files were deleted or set aside. Commits."""
    now = now or datetime.now()
    cutoff = (now - timedelta(days=KEEP_REMOVED_DAYS)).isoformat(timespec="seconds")
    gone = con.execute("SELECT id, file FROM back_scan WHERE removed_at < ?", (cutoff,)).fetchall()
    con.executemany("DELETE FROM back_scan WHERE id = ?", ((r["id"],) for r in gone))
    con.commit()
    root, done = folder(cfg), 0
    if not root.is_dir():
        return 0
    for r in gone:
        if (root / r["file"]).is_file():
            (root / r["file"]).unlink(missing_ok=True)
            done += 1
    kept = {r[0] for r in con.execute("SELECT file FROM back_scan")}
    for path in [*root.iterdir(), *root.glob("*/*")]:
        if path.parent.name == SET_ASIDE or path.relative_to(root).as_posix() in kept or not path.is_file():
            continue
        if datetime.fromtimestamp(path.stat().st_mtime) >= now - LEFT_OVER:
            continue
        if path.parent == root:  # one that was being received when LineageBox stopped: never attached
            path.unlink(missing_ok=True)
        else:
            (root / SET_ASIDE).mkdir(exist_ok=True)
            path.replace(root / SET_ASIDE / path.name)  # names are random: no two the same
        done += 1
    return done
