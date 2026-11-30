"""The clock, on the phone (6.66.0): GET /api/mobile/v1/clock and POST /api/mobile/v1/clock/fix (contract section 34).

The same answer as the Date & time page's warning box (clockhealth.py, 6.65.0), for anyone who may view: whether the
clock is synchronized, by which service, how far it is from the hardware clock, and what is wrong with the hint.
An operator or administrator on a full phone (capability `clock_fix`) can use the page's two buttons:
  resync     restart network time (with chrony: wait for a usable time server, then correct the clock at once)
  from-rtc   set the clock from the hardware clock; the root helper refuses while network time has synchronized the
             clock, and to a date outside 2024-2100
Idempotency-Key required, as for every change from a phone. The audit log records it with the phone."""
import subprocess, time
from typing import Literal
from fastapi import Depends, HTTPException, Request
from pydantic import BaseModel
from auth import current_user
from audit import audit
from mobileapi import router, reply, require, idempotent
import clock, clockhealth

PROBLEMS = ("", "off", "far", "unsynced")


def run(args):
    return subprocess.run(args, capture_output=True, text=True, timeout=45, env=clock.ENV, stdin=subprocess.DEVNULL)


def view():
    try:
        i = clockhealth.info()
    except Exception:
        i = {"available": False}
    p = clock.props()
    src = i.get("sources") if isinstance(i.get("sources"), dict) else None
    off = i.get("rtc_offset")
    return {
        "available": bool(i.get("available")), "now": int(time.time()), "timezone": p.get("Timezone", "")[:64],
        "ntp": i.get("ntp") is True, "synced": i.get("synced") is True, "service": str(i.get("service") or "")[:32],
        "rtc_offset": off if isinstance(off, int) and not isinstance(off, bool) else None,
        "sources": {"usable": int(src["usable"]), "total": int(src["total"])} if src else None,
        "problem": i.get("problem") if i.get("problem") in PROBLEMS else "",
        "title": str(i.get("title") or "")[:200], "hint": str(i.get("hint") or "")[:600],
    }


@router.get("/clock")
def get_clock(request: Request, user: str = Depends(current_user)):
    require(request, user, "view")
    return reply(request, view())


class Fix(BaseModel):
    action: Literal["resync", "from-rtc"]


@router.post("/clock/fix")
def fix(body: Fix, request: Request, user: str = Depends(current_user)):
    require(request, user, "clock_fix")
    ph = getattr(request.state, "phone", None) or {}

    def make():
        ev = "clock_resync" if body.action == "resync" else "clock_from_rtc"
        try:
            r = run([clock.SUDO, "-n", clock.HELPER, body.action])
        except subprocess.TimeoutExpired:
            audit(user, request.client.host, ev, target="-", ok=False, error="timeout", phone=ph.get("id", ""))
            raise HTTPException(504, "The helper took too long to answer")
        ok = r.returncode == 0
        msg = (r.stderr or r.stdout).strip()[:300]
        audit(user, request.client.host, ev, target="-", ok=ok, phone=ph.get("id", ""), **({} if ok else {"error": msg[:200]}))
        if not ok:
            raise HTTPException(400, msg or "The helper failed")
        return 200, {"action": body.action, "clock": view()}
    return idempotent(request, user, "clock_fix", body.model_dump(), make)
