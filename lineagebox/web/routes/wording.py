"""The family's words in other languages (wording.py): what "In other languages" on a person's, a photo's, a tag's, an
album's and a document's page saves. Whoever may change the words themselves may say them in another language. Each is
kept on Recent changes with an Undo (changes.tracking), and search finds the new words at once, or on the worker's next
pass when they are on many photos."""
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import Field

from lineagebox import catalog, changes, places, tagging, wording
from lineagebox.i18n import gettext
from lineagebox.web.common import ADMIN, MEMBER, from_app, image_or_404, people_or_404
from lineagebox.web.deps import con, site, viewer, writer
from lineagebox.web.routes.albums import _own_album
from lineagebox.web.site import Site

router = APIRouter()
ACCESS = {
    "/api/people/{person_id}/wording": MEMBER,
    "/api/people/{person_id}/story/wording": MEMBER,
    "/api/images/{image_id}/caption/wording": MEMBER,
    "/api/images/{image_id}/place/wording": MEMBER,
    "/api/tags/{tag_id}/wording": ADMIN,  # as renaming it
    "/api/albums/{album_id}/wording": MEMBER,  # whoever made it, or an admin
    "/api/albums/{album_id}/photos/{image_id}/wording": MEMBER,  # the same
    "/api/historical/{paper_id}/wording": MEMBER,
}
# {"name:ru": "Эмма"}: a field and a language, and the words (wording.save)
Words = Annotated[dict[str, Annotated[str, Field(max_length=2200)]], Field(max_length=200)]
Story = Annotated[dict[str, Annotated[str, Field(max_length=21000)]], Field(max_length=50)]


def _save(s: Site, w, v, kind: str, item, words: dict[str, str], tab: str, summary: str,
          searched: bool = True) -> dict:
    """Keep the words, and have the photos they are found by (if they are: searched) searched again. tab: the kind of
    change, as Recent changes groups them."""
    with changes.tracking(w, v, tab, summary, wording.spec(kind, item)) as kept:
        wording.save(w, kind, item, words, v.account_id)
    if kept.id is None:
        return {"message": gettext("Nothing changed.")}
    ids = sorted(wording.photos(w, [wording.row_of(kind, item)])) if searched else []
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


@router.post("/api/people/{person_id}/story/wording", dependencies=[Depends(from_app)])
def story_wording(person_id: int, body: Story, v=Depends(viewer), c=Depends(con), w=Depends(writer),
                  s: Site = Depends(site)):
    people_or_404(c, person_id)
    p = catalog.person(c, person_id)
    if not p["biography"]:
        raise HTTPException(404, "Nobody has written their life story yet: reload the page.")
    return _save(s, w, v, "person", person_id, body, "person", f"Wrote {p['name']}'s life story in other languages",
                 searched=False)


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


@router.post("/api/albums/{album_id}/photos/{image_id}/wording", dependencies=[Depends(from_app)])
def album_caption_wording(album_id: int, image_id: int, body: Words, v=Depends(viewer), c=Depends(con),
                          w=Depends(writer), s: Site = Depends(site)):
    a = _own_album(c, v, album_id)
    if not c.execute("SELECT 1 FROM album_photo WHERE album_id = ? AND image_id = ? AND caption != ''",
                     (album_id, image_id)).fetchone():
        raise HTTPException(404, "The album has no caption for this photo any more: reload the page.")
    return _save(s, w, v, "album caption", (album_id, image_id), body, "album",
                 f"Wrote a caption in the album “{a['name']}” in other languages")


@router.post("/api/images/{image_id}/place/wording", dependencies=[Depends(from_app)])
def place_wording(image_id: int, body: Words, v=Depends(viewer), c=Depends(con), w=Depends(writer),
                  s: Site = Depends(site)):
    """What the place this photo is at is called in other languages, for every photo at a place of that name: anyone
    who sees the photo, as they may put it on the map."""
    image_or_404(c, image_id)
    name = places.written_name(c, image_id, places.photo_place(c, image_id, catalog.image(c, image_id)))
    if not name:
        raise HTTPException(404, "The place has no name any more: reload the page.")
    return _save(s, w, v, "place", name, body, "places", f"Wrote the place “{name}” in other languages")


@router.post("/api/historical/{paper_id}/wording", dependencies=[Depends(from_app)])
def paper_wording(paper_id: int, body: Words, v=Depends(viewer), c=Depends(con), w=Depends(writer),
                  s: Site = Depends(site)):
    row = c.execute("SELECT title FROM document WHERE image_id = ?", (paper_id,)).fetchone()
    if row is None:
        raise HTTPException(404, "No such document")
    return _save(s, w, v, "paper", paper_id, body, "documents", f"Wrote “{row['title']}” in other languages")
