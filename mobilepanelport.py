"""7.9.83: the panel's own port on the phone (contract section 53), as on the web's Panel access page (7.9.76).

  GET  /api/mobile/v1/panelport            {port, old, until, here, moved, old_users (admins, 7.9.84)}   any paired phone
  POST /api/mobile/v1/panelport/close-old  {port}                            capability panelport_close; Idempotency-Key

port: the port the panel listens on. old/until: the port that still answers after a move, and until when (Unix seconds),
or null. here: the port this request came in on. moved: as in the summary (this request came in on the old port).

Closing the old port is for administrators on a full phone, as it is for administrators on the web (there with password
and code; on the phone the app asks for fingerprint or PIN first, as for every change). It is refused while this phone
itself still uses the old port: it would cut itself off (the app moves to the new port by itself first, 7.9.76). Moving
the panel to another port stays on the web. Recorded in the audit log as `panel_port_close_old`, with the phone."""
from fastapi import Depends, HTTPException, Request
import panelport
from audit import audit
from auth import current_user
from mobileapi import router, reply, require, idempotent


def view(request):
    o = panelport.old()
    return {"port": panelport.current(), "old": o[0] if o else None, "until": o[1] if o else None,
            "here": panelport.request_port(request), "moved": panelport.moved_for(request)}


def view_for(request, user):
    out = view(request)
    if panelport.is_admin(user):        # 7.9.84: who still uses the old port, for administrators only
        out["old_users"] = panelport.old_users()
    return out


@router.get("/panelport")
def get_port(request: Request, user: str = Depends(current_user)):
    return reply(request, view_for(request, user))


@router.post("/panelport/close-old")
def close_old(request: Request, user: str = Depends(current_user)):
    require(request, user, "panelport_close")
    ph = getattr(request.state, "phone", None) or {}

    def make():
        o = panelport.old()
        if o is None and not panelport.expired():
            raise HTTPException(409, "No old port is answering.")
        if o is not None and panelport.request_port(request) == o[0]:
            raise HTTPException(409, f"This phone still uses the old port {o[0]}. Open Home once so it moves to port {panelport.current()}, then close the old one.")
        panelport.helper("close-old")
        panelport.forget_users()
        audit(user, request.client.host, "panel_port_close_old", target=str(o[0] if o else "-"), ok=True, phone=ph.get("id", ""))
        return 200, view_for(request, user)
    return idempotent(request, user, "panelport_close", {}, make)
