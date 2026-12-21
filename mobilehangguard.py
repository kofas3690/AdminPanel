"""Hang guard on the phone (7.9.57; the web's Hang guard page, 7.9.48), on the v1 router.

GET  /api/mobile/v1/hangguard                     how the last boot ended, and the three protections with their state
POST /api/mobile/v1/hangguard/recommended         turn on every protection that is off (earlyoom only when installed)
POST /api/mobile/v1/hangguard/{item} {on}         item: earlyoom, restart, journal

Reading is for anyone who may view, as on the web. The switches need capability hangguard_manage (administrators on a
full phone, as the web's switches are for administrators) and an Idempotency-Key. Both POSTs answer with the same body
as the GET, read again after the change.
"""
from fastapi import Depends, HTTPException, Request
from pydantic import BaseModel
from auth import current_user
from audit import audit
from mobileapi import router, reply, require, idempotent
import hangguard

ITEMS = ("earlyoom", "restart", "journal")
SIGNS = 10            # the newest signs of the last boot the phone gets (the web shows up to 20)
SIGN_CHARS = 300


def _protections(s):
    eo, j, rs = s.get("earlyoom") or {}, s.get("journal") or {}, s.get("restart") or {}
    vals = rs.get("values") or {}
    return [
        {"id": "earlyoom", "title": "Free memory before the server freezes", "on": bool(eo.get("active")),
         "available": bool(eo.get("installed")),
         "detail": "earlyoom ends the program using the most memory when memory and swap are almost full. Never SSH, systemd, nginx, the panel, the VPN or Docker.",
         "note": "" if eo.get("installed") else "Install it first: sudo apt install earlyoom (Fedora and the RHEL family: sudo dnf install earlyoom)."},
        {"id": "restart", "title": "Restart by itself after a kernel crash", "on": bool(rs.get("on")), "available": True,
         "detail": "The server restarts 10 seconds after a kernel crash or a processor stuck in the kernel.",
         "note": f"kernel.panic {vals.get('kernel.panic')}, panic_on_oops {vals.get('kernel.panic_on_oops')}, softlockup_panic {vals.get('kernel.softlockup_panic')}"},
        {"id": "journal", "title": "Keep the log across restarts", "on": bool(j.get("kept")), "available": True,
         "detail": "The journal is kept on disk (at most 300 MB), so the log of a boot that froze is still there.",
         "note": f"Now {j.get('size')} on disk." if j.get("kept") and j.get("size") else ""},
    ]


def phone_view(s):
    lb, v = s.get("last_boot") or {}, s.get("verdict")
    signs = [{"t": x.get("t"), "kind": x.get("kind"), "m": str(x.get("m", ""))[:SIGN_CHARS], "u": str(x.get("u", ""))[:80]}
             for x in (lb.get("signs") or [])[-SIGNS:]]
    prot = _protections(s)
    return {
        "boot": s.get("boot"),
        "last_boot": {"known": bool(lb.get("known")), "clean": bool(lb.get("clean")), "start": lb.get("start"), "end": lb.get("end"),
                      "boots": lb.get("boots", 0),
                      "title": v["title"] if v else "", "detail": v["detail"] if v else "", "kinds": v["kinds"] if v else [],
                      "signs": signs if v else []},
        "protections": prot,
        "todo": [p["id"] for p in prot if p["available"] and not p["on"]],
        "memory_mb": s.get("memory_mb"), "swap_mb": s.get("swap_mb"),
        "watchdog": {"device": bool((s.get("watchdog") or {}).get("device")), "runtime": (s.get("watchdog") or {}).get("runtime") or ""},
    }


@router.get("/hangguard")
def mobile_hangguard(request: Request, user: str = Depends(current_user)):
    require(request, user, "view")
    return reply(request, phone_view(hangguard.status()))


@router.post("/hangguard/recommended")
def mobile_hangguard_all(request: Request, user: str = Depends(current_user)):
    require(request, user, "hangguard_manage")
    ph = getattr(request.state, "phone", None) or {}

    def make():
        todo = phone_view(hangguard.status(fresh=True))["todo"]
        for item in todo:
            try:
                hangguard._apply(item, True)
            except HTTPException:
                audit(user, request.client.host, "hangguard", target=item, on=True, ok=False, phone=ph.get("id", ""))
                raise
            audit(user, request.client.host, "hangguard", target=item, on=True, ok=True, phone=ph.get("id", ""))
        return 200, phone_view(hangguard.status(fresh=True))
    return idempotent(request, user, "hangguard_all", {}, make)


class Switch(BaseModel):
    on: bool


@router.post("/hangguard/{item}")
def mobile_hangguard_set(item: str, body: Switch, request: Request, user: str = Depends(current_user)):
    require(request, user, "hangguard_manage")
    if item not in ITEMS:
        raise HTTPException(404, "No such protection")
    ph = getattr(request.state, "phone", None) or {}

    def make():
        try:
            hangguard._apply(item, body.on)
        except HTTPException:
            audit(user, request.client.host, "hangguard", target=item, on=body.on, ok=False, phone=ph.get("id", ""))
            raise
        audit(user, request.client.host, "hangguard", target=item, on=body.on, ok=True, phone=ph.get("id", ""))
        return 200, phone_view(hangguard.status(fresh=True))
    return idempotent(request, user, "hangguard:" + item, body.model_dump(), make)
