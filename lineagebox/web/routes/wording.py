"""The family's words in other languages (wording.py): what "In other languages" on a person's, a photo's, a tag's, an
album's and a document's page saves. Whoever may change the words themselves may say them in another language. Each is
kept on Recent changes with an Undo (changes.tracking), and search finds the new words at once, or on the worker's next
pass when they are on many photos."""
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import Field

from lineagebox import catalog, changes, tagging, wording
from lineagebox.i18n import gettext
from lineagebox.web.common import ADMIN, MEMBER, from_app, image_or_404, people_or_404
from lineagebox.web.deps import con, site, viewer, writer
from lineagebox.web.routes.albums import _own_album
from lineagebox.web.site import Site

router = APIRouter()
ACCESS = {
    "/api/people/{person_id}/wording": MEMBER,
    "/api/images/{image_id}/caption/wording": MEMBER,
    "/api/tags/{tag_id}/wording": ADMIN,  # as renaming it
    "/api/albums/{album_id}/wording": MEMBER,  # whoever made it, or an admin
    "/api/historical/{paper_id}/wording": MEMBER,
}
# {"name:ru": "Эмма"}: a field and a language, and the words (wording.save)
Words = Annotated[dict[str, Annotated[str, Field(max_length=2200)]], Field(max_length=200)]


def _save(s: Site, w, v, kind: str, item_id: int, words: dict[str, str], tab: str, summary: str) -> dict:
    """Keep the words, and have the photos they are found by searched again. tab: the kind of change, as Recent changes
    groups them."""
    with changes.tracking(w, v, tab, summary, wording.spec(kind, item_id)) as kept:
        wording.save(w, kind, item_id, words, v.account_id)
    if kept.id is None:
        return {"message": gettext("Nothing changed.")}
    ids = sorted(wording.photos(w, [dict.fromkeys(wording.COLUMNS) | {wording.KINDS[kind].column: item_id}]))
    later = tagging.reindex_many(w, ids)
    w.commit()
    if later:
        s.ask_worker()
    return {"message": gettext("Saved. Search finds them by it in a few minutes.") if later else gettext("Saved."),
            "undo": kept.id, "reload": True}


@router.post("/api/people/{person_id}/wording", dependencies=[Depends(from_app)])
def person_wording(person_id: int, body: Words, v=Depends(viewer), c=Depends(con), w=Depends(writer),
                   s: Site = Depends(site)):
    people_or_404(c, person_id)
    name = catalog.person(c, person_id)["name"]
    return _save(s, w, v, "person", person_id, body, "person", f"Wrote {name}'s name in other languages")


@router.post("/api/images/{image_id}/caption/wording", dependencies=[Depends(from_app)])
def caption_wording(image_id: int, body: Words, v=Depends(viewer), c=Depends(con), w=Depends(writer),
                    s: Site = Depends(site)):
    image_or_404(c, image_id)
    row = c.execute("SELECT id FROM comment WHERE image_id = ? AND kind = 'caption'", (image_id,)).fetchone()
    if row is None:
        raise HTTPException(404, "The photo has no caption any more: reload the page.")
    return _save(s, w, v, "caption", row["id"], body, "words", "Wrote a photo's caption in other languages")


@router.post("/api/tags/{tag_id}/wording", dependencies=[Depends(from_app)])
def tag_wording(tag_id: int, body: Words, v=Depends(viewer), w=Depends(writer), s: Site = Depends(site)):
    row = w.execute("SELECT name FROM tag WHERE id = ?", (tag_id,)).fetchone()
    if row is None:
        raise HTTPException(404, "There is no such tag any more: it was merged into another.")
    return _save(s, w, v, "tag", tag_id, body, "tags", f"Wrote the tag “{row['name']}” in other languages")


@router.post("/api/albums/{album_id}/wording", dependencies=[Depends(from_app)])
def album_wording(album_id: int, body: Words, v=Depends(viewer), c=Depends(con), w=Depends(writer),
                  s: Site = Depends(site)):
    a = _own_album(c, v, album_id)
    return _save(s, w, v, "album", album_id, body, "album", f"Wrote the album “{a['name']}” in other languages")


@router.post("/api/historical/{paper_id}/wording", dependencies=[Depends(from_app)])
def paper_wording(paper_id: int, body: Words, v=Depends(viewer), c=Depends(con), w=Depends(writer),
                  s: Site = Depends(site)):
    row = c.execute("SELECT title FROM document WHERE image_id = ?", (paper_id,)).fetchone()
    if row is None:
        raise HTTPException(404, "No such document")
    return _save(s, w, v, "paper", paper_id, body, "documents", f"Wrote “{row['title']}” in other languages")
