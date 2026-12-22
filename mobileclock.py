"""The clock, on the phone (6.66.0): GET /api/mobile/v1/clock and POST /api/mobile/v1/clock/fix (contract section 34).

The same answer as the Date & time page's warning box (clockhealth.py, 6.65.0), for anyone who may view: whether the
clock is synchronized, by which service, how far it is from the hardware clock, and what is wrong with the hint.
An operator or administrator on a full phone (capability `clock_fix`) can use the page's two buttons:
  resync     restart network time (with chrony: wait for a usable time server, then correct the clock at once)
  from-rtc   set the clock from the hardware clock; the root helper refuses while network time has synchronized the
             clock, and to a date outside 2024-2100
Idempotency-Key required, as for every change from a phone. The audit log records it with the phone.

7.9.35 + 7.9.36: GET also gives `servers` (the panel's own time servers, beside the system's) and `chrony` (chrony's
time servers, each with how it is doing). An administrator on a full phone (capability `clock_servers`) can set them with
POST /api/mobile/v1/clock/servers, as under Time servers on the Date & time page.

7.9.74: POST /api/mobile/v1/clock/set {now} sets the clock from the phone's own clock, as the web's "Fix the clock"
(7.9.70) does from the browser's: the helper checks the time again (2024 to 2100), sets it through a systemd job, turns
network time on and saves it to the hardware clock. Administrators on a full phone (capability clock_set), as on the
web. Closer than a minute, nothing is changed (409). The app offers it on Home when the clocks differ by over 2 minutes."""
import re, json, subprocess, time
from typing import Literal
from pydantic import Field
from fastapi import Depends, HTTPException, Request
from pydantic import BaseModel
from auth import current_user
from audit import audit
from mobileapi import router, reply, require, idempotent
import clock, clockhealth

PROBLEMS = ("", "off", "far", "unsynced")
STATES = ("*", "+", "-", "?", "x", "~")
NAME_RE = re.compile(r"[a-z0-9.:-]+")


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
        "servers": own(), "chrony": chrony(i),                      # 7.9.36
    }


def own():
    """7.9.36: the panel's own time servers (Time servers, 7.9.35), or [] when none or unreadable."""
    try:
        o = clock.own_servers() or {}
    except Exception:
        return []
    v = o.get("servers")
    return [str(x)[:253] for x in v[:5] if isinstance(x, str)] if isinstance(v, list) else []


def chrony(i):
    """7.9.36: chrony's time servers [{name, state, words}], up to 20; [] without chrony."""
    if i.get("service") != "chrony":
        return []
    try:
        rows = clockhealth.chrony_list()
    except Exception:
        return []
    return [{"name": str(r.get("name"))[:253], "state": r.get("state"), "words": str(r.get("words") or "")[:40]}
            for r in rows[:20] if isinstance(r, dict) and r.get("state") in STATES]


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


class SetNow(BaseModel):
    now: int = Field(ge=1704067200000, le=4102444800000)   # the phone's clock, milliseconds since 1970 (2024 to 2100)


@router.post("/clock/set")
def set_now(body: SetNow, request: Request, user: str = Depends(current_user)):
    require(request, user, "clock_set")
    ph = getattr(request.state, "phone", None) or {}

    def make():
        target = body.now / 1000
        off = target - time.time()
        if abs(off) < clock.FIX_MIN:
            raise HTTPException(409, "The server's clock is already within a minute of your phone's; nothing was changed.")
        shown = f"{'+' if off > 0 else '-'}{abs(int(off))} s"
        try:
            r = run([clock.SUDO, "-n", clock.HELPER, "fix", str(int(round(target)))])
        except subprocess.TimeoutExpired:
            audit(user, request.client.host, "clock_fix", target=shown, ok=False, error="timeout", phone=ph.get("id", ""))
            raise HTTPException(504, "The helper took too long to answer")
        ok = r.returncode == 0
        msg = (r.stderr or r.stdout).strip()[:300]
        audit(user, request.client.host, "clock_fix", target=shown, ok=ok, phone=ph.get("id", ""), **({} if ok else {"error": msg[:200]}))
        if not ok:
            raise HTTPException(400, msg or "The helper failed")
        try:
            out = json.loads((r.stdout or "").strip().splitlines()[-1])
        except (ValueError, IndexError):
            out = {}
        if not isinstance(out, dict):
            out = {}
        return 200, {"offset": int(round(off)), "ntp": str(out.get("ntp") or "")[:32], "service": str(out.get("service") or "")[:32],
                     "rtc": bool(out.get("rtc")), "clock": view()}
    return idempotent(request, user, "clock_set", body.model_dump(), make)


class Servers(BaseModel):
    servers: list[str] = Field(default_factory=list, max_length=5)


@router.post("/clock/servers")
def set_servers(body: Servers, request: Request, user: str = Depends(current_user)):
    """7.9.36: use these time servers beside the system's own (plain NTP, UDP port 123), or with none, the system's own
    only. Administrators on a full phone (capability clock_servers). The helper checks every name again."""
    require(request, user, "clock_servers")
    names = [n.strip().lower() for n in body.servers if n.strip()]
    for n in names:
        if len(n) > 253 or not NAME_RE.fullmatch(n) or n.startswith("-"):
            raise HTTPException(400, f"{n[:60]} is not a host name or an address")
    ph = getattr(request.state, "phone", None) or {}

    def make():
        args = ["servers", "set", *names] if names else ["servers", "clear"]
        target = " ".join(names)[:200] if names else "the system's own"
        try:
            r = run([clock.SUDO, "-n", clock.HELPER, *args])
        except subprocess.TimeoutExpired:
            audit(user, request.client.host, "clock_servers", target=target, ok=False, error="timeout", phone=ph.get("id", ""))
            raise HTTPException(504, "The helper took too long to answer")
        ok = r.returncode == 0
        msg = (r.stderr or r.stdout).strip()[:300]
        audit(user, request.client.host, "clock_servers", target=target, ok=ok, phone=ph.get("id", ""), **({} if ok else {"error": msg[:200]}))
        if not ok:
            raise HTTPException(400, msg or "The helper failed")
        reached = None
        try:
            out = json.loads((r.stdout or "").strip().splitlines()[-1])
            reached = out.get("reached") if isinstance(out.get("reached"), bool) else None
        except (ValueError, IndexError, AttributeError):
            pass
        return 200, {"servers": names, "reached": reached, "clock": view()}
    return idempotent(request, user, "clock_servers", body.model_dump(), make)
