"""Scans of the backs of photos attached by hand (back_scans.py): the pictures, attaching one, and taking it away.

Anyone who can see a photo may attach a scan of its back when it has none; whoever attached the one it has, or an
admin, may put another in its place or take it away. Each change is kept for Undo (changes.tracking).
"""
import asyncio
import secrets

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import FileResponse
from starlette.concurrency import run_in_threadpool

from lineagebox import back_scans, changes, uploads
from lineagebox.i18n import gettext
from lineagebox.web.common import MEMBER, PRIVATE, derivative, from_app, image_or_404
from lineagebox.web.deps import con, site, viewer, writer
from lineagebox.web.site import Site

router = APIRouter()
_KEEPING = asyncio.Semaphore(2)  # scans being opened at once (each held in memory whole, up to MOST_MB)
ACCESS = {
    "/back-scan/{scan_id}": MEMBER,
    "/back-scan/{scan_id}/original": MEMBER,
    "/api/back-scans": MEMBER,
    "/api/back-scans/{scan_id}/remove": MEMBER,  # whoever attached it, or an admin (back_scans.may_change)
}
BODIES = {"/api/back-scans": None}  # over common.BODY_MOST: read in pieces, to back_scans.MOST_MB


def _scan_or_404(c, scan_id: int):
    row = back_scans.get(c, scan_id)  # c: a member finds only the backs of photos they see
    if row is None:
        raise HTTPException(404, "No such scan")
    return row


@router.get("/back-scan/{scan_id}")
def back_picture(scan_id: int, c=Depends(con), s: Site = Depends(site)):
    """A scan as the photo's page shows it: a JPEG, whatever kind of file it is."""
    return derivative(back_scans.preview(s.cfg, _scan_or_404(c, scan_id)), "image/jpeg")


@router.get("/back-scan/{scan_id}/original")
def back_original(scan_id: int, c=Depends(con), s: Site = Depends(site)):
    """The scan as it was sent, to download."""
    path = back_scans.path_of(s.cfg, _scan_or_404(c, scan_id))
    if not path.is_file():
        raise HTTPException(404, "That file isn't there any more")
    return FileResponse(path, media_type=back_scans.KINDS[path.suffix], filename=f"back-{scan_id}{path.suffix}",
                        headers=PRIVATE)


def _spec(image_id: int):
    return lambda new: [("back_scan", "image_id = ?", (image_id,))]


@router.post("/api/back-scans", dependencies=[Depends(from_app)])
async def attach_back(request: Request, image: int, name: str = Query(min_length=1, max_length=1000),
                      v=Depends(viewer), c=Depends(con), w=Depends(writer), s: Site = Depends(site)):
    """A scan of a photo's back, as the request's body (name: its file's), in place of the one it has, if any."""
    kind = "." + name.rpartition(".")[2].lower()
    if kind not in back_scans.KINDS:
        raise back_scans.Problem("The scan of a back can be a JPEG, PNG, TIFF or HEIC picture.")
    most = back_scans.MOST_MB * 2**20
    size = int(request.headers.get("content-length") or 0)

    def allowed():
        _may_attach(c, v, image)
        if v.limited and not s.upload_tries.allow(str(v.account_id)):
            raise HTTPException(429, "That's a lot of files at once: wait an hour, then go on.")

    await run_in_threadpool(allowed)  # before anything is read
    if size > most:
        raise uploads.TooBig("The scan of a back can be up to %(n)s MB.", n=back_scans.MOST_MB)
    into = back_scans.folder(s.cfg) / f"{secrets.token_hex(8)}{kind}"
    try:
        received = await uploads.receive(request.stream(), into, most, size)
    except uploads.Problem as e:  # said of the file as they know it
        raise type(e)(str(e).replace(into.name, name)) from None
    try:
        async with _KEEPING:
            return await run_in_threadpool(_keep, c, w, v, s, image, received)
    finally:
        await run_in_threadpool(received.unlink, True)  # one that couldn't be kept


def _may_attach(c, v, image_id: int) -> None:
    image_or_404(c, image_id)
    if c.execute("SELECT media FROM image WHERE id = ?", (image_id,)).fetchone()[0] != "photo":
        raise back_scans.Problem("Only a photo has a back.")
    now = back_scans.of(c, image_id)
    if now is not None and not back_scans.may_change(now, v.account_id, v.admin):
        raise HTTPException(403, "Only whoever attached the scan of its back, or an admin, can change it.")


def _keep(c, w, v, s: Site, image_id: int, received) -> dict:
    _may_attach(c, v, image_id)  # again: someone else may have attached one while this one was sent
    with changes.tracking(w, v, "back", "Attached a scan of a photo's back", _spec(image_id)) as kept:
        scan_id = back_scans.attach(w, s.cfg, image_id, received, v.account_id)
    return {"id": scan_id, "undo": kept.id, "reload": True,
            "message": gettext("The back is attached: turn the photo over.")}


@router.post("/api/back-scans/{scan_id}/remove", dependencies=[Depends(from_app)])
def remove_back(scan_id: int, v=Depends(viewer), c=Depends(con), w=Depends(writer)):
    row = _scan_or_404(c, scan_id)
    if not back_scans.may_change(row, v.account_id, v.admin):
        raise HTTPException(403, "Only whoever attached the scan of its back, or an admin, can change it.")
    with changes.tracking(w, v, "back", "Took the scan of a photo's back away", _spec(row["image_id"])) as kept:
        back_scans.remove(w, row["image_id"])
    return {"undo": kept.id, "reload": True, "message": gettext("The scan of the back is taken away.")}
