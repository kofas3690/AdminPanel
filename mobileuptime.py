"""Uptime monitors on the phone (7.9.42; the Uptime page, 7.9.41), on the v1 router.

GET  /api/mobile/v1/uptime                    every monitor: its status, uptime over 24 hours, 7 and 30 days, its last
                                              response time and its last 60 heartbeats (anyone who may view)
GET  /api/mobile/v1/uptime/{id}               one monitor, the same
GET  /api/mobile/v1/uptime/{id}/history?rng=  its response time and share up, in about 240 buckets (1h, 24h, 7d, 30d)
POST /api/mobile/v1/uptime/{id}/pause {paused} capability uptime_manage (administrators on a full phone); Idempotency-Key
POST /api/mobile/v1/uptime/{id}/check          check it now; the same capability; Idempotency-Key

Adding, editing and removing a monitor stay on the web (Uptime page). A monitor that is down is the event uptime_down,
and a certificate that expires soon uptime_certificate (mobileevents.py); both open the uptime screen at that monitor.
"""
import re, time
from fastapi import Depends, HTTPException, Request
from pydantic import BaseModel
from auth import current_user
from audit import audit
from mobileapi import router, reply, require, idempotent
import uptime

ID_RE = re.compile(r"[0-9a-f]{12}")
STATUSES = ("up", "down", "pending", "paused", "waiting")
PHONE_RANGES = ("1h", "24h", "7d", "30d")              # the contract's four (the web has 6h too since 7.9.43)


def _num(v):
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def phone_view(v):
    """One monitor as the phone gets it: the web's view, bounded, its heartbeats as [time, up, ms]. A monitor in a
    maintenance window (7.9.49) is "paused" to the phone, whose apps know no other word for not being checked, and its
    message says which window and until when."""
    st, msg = v.get("status"), str(v.get("msg") or "")
    mw = v.get("maintenance")
    if st == "maintenance" and mw:
        st, msg = "paused", f"In maintenance ({mw['title']}) until " + time.strftime("%d %b %H:%M", time.localtime(mw["until"])) + ": not checked, no alerts."
    return {"id": v["id"], "name": str(v.get("name", ""))[:60], "kind": v.get("kind"), "target": str(v.get("target", ""))[:500],
            "interval": _num(v.get("interval")), "paused": bool(v.get("paused")), "status": st if st in STATUSES else "waiting",
            "msg": msg[:300], "last": _num(v.get("last")), "ms": _num(v.get("ms")), "since": _num(v.get("since")),
            "up24": _num(v.get("up24")), "up7d": _num(v.get("up7d")), "up30d": _num(v.get("up30d")), "avg24": _num(v.get("avg24")),
            "cert_left": _num(v.get("cert_left")) if v.get("kind") == "http" else None,
            "beats": [[b["t"], bool(b["ok"]), _num(b.get("ms"))] for b in (v.get("beats") or [])[-uptime.BEATS_SHOWN:]]}


def _one(mid):
    if not ID_RE.fullmatch(mid):
        raise HTTPException(400, "Not a monitor")
    m = uptime.monitors.get(mid)
    if not m:
        raise HTTPException(404, "No such monitor")
    return m


@router.get("/uptime")
def mobile_uptime(request: Request, user: str = Depends(current_user)):
    require(request, user, "view")
    d = uptime.listing(user)
    count = {k: d["count"].get(k, 0) for k in STATUSES}
    count["paused"] += d["count"].get("maintenance", 0)            # 7.9.49: shown to the phone as paused
    return reply(request, {"monitors": [phone_view(v) for v in d["monitors"]], "count": count, "keep_days": d["keep_days"]})


@router.get("/uptime/{mid}")
def mobile_uptime_one(mid: str, request: Request, user: str = Depends(current_user)):
    require(request, user, "view")
    return reply(request, phone_view(uptime.view(mid, _one(mid))))


@router.get("/uptime/{mid}/history")
def mobile_uptime_history(mid: str, request: Request, rng: str = "24h", user: str = Depends(current_user)):
    require(request, user, "view")
    _one(mid)
    if rng not in PHONE_RANGES:
        raise HTTPException(400, "Range is 1h, 24h, 7d or 30d")
    h = uptime.history(mid, uptime.RANGES[rng])
    return reply(request, {"range": rng, "step": h["step"], "points": h["points"]})


class Pause(BaseModel):
    paused: bool


@router.post("/uptime/{mid}/pause")
def mobile_uptime_pause(mid: str, body: Pause, request: Request, user: str = Depends(current_user)):
    require(request, user, "uptime_manage")
    m = _one(mid)
    ph = getattr(request.state, "phone", None) or {}

    def make():
        uptime.monitors[mid] = {**m, "paused": body.paused}
        if body.paused:
            with uptime._lock:
                uptime._state.pop(mid, None)
        audit(user, request.client.host, "uptime_pause" if body.paused else "uptime_resume", target=m["name"][:60], phone=ph.get("id", ""))
        return 200, phone_view(uptime.view(mid, uptime.monitors.get(mid)))
    return idempotent(request, user, "uptime_pause:" + mid, body.model_dump(), make)


@router.post("/uptime/{mid}/check")
def mobile_uptime_check(mid: str, request: Request, user: str = Depends(current_user)):
    require(request, user, "uptime_manage")
    m = _one(mid)

    def make():
        with uptime._lock:
            if (uptime._state.get(mid) or {}).get("running"):
                raise HTTPException(409, "It is being checked right now.")
            uptime._state.setdefault(mid, {})["running"] = True
        try:
            uptime.run_check(mid, m)
        finally:
            with uptime._lock:
                uptime._state.setdefault(mid, {})["running"] = False
        return 200, phone_view(uptime.view(mid, uptime.monitors.get(mid)))
    return idempotent(request, user, "uptime_check:" + mid, {}, make)
