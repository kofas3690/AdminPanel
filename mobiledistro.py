"""The server's distribution logo for the phone app: GET /api/mobile/v1/distro (docs/mobile-api-v1.md, section 19).

Read only. Returns the short distribution name and, when the system has a logo (see distrologo.py), the image itself as base64
inside the normal envelope, so the phone gets it over the same pinned connection as everything else. Only .svg and .png files of
at most 120 KB are sent. With no logo the field is null and the app shows its own icon. Any phone that may view may read it."""
import base64
from fastapi import Depends, Request
from auth import current_user
import distrologo
from mobileapi import router, reply, require

MAX_BYTES = 120 * 1024


@router.get("/distro")
def distro(request: Request, user: str = Depends(current_user)):
    require(request, user, "view")
    v = distrologo.info()
    logo = None
    p = v["path"]
    if p is not None:
        try:
            data = p.read_bytes()
        except OSError:
            data = b""
        if 0 < len(data) <= MAX_BYTES:
            logo = {"type": distrologo.TYPES.get(p.suffix.lower(), ""), "data": base64.b64encode(data).decode("ascii")}
    return reply(request, {"name": v["name"], "logo": logo})
