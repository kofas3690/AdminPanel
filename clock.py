"""Date & time: show the clock, time zone, network time (NTP) and hostname, and change the last three.

Reading uses timedatectl as the panel's own account, which needs no privileges. Changing goes through a root
helper that re-checks every value. The time itself is never set by hand: with network time on, the machine
keeps it right, and a hand-set time is a common cause of certificate and login trouble.
(7.9.70: one exception, POST /fix, when the clock is far off and network time could not correct it: see fix().)
"""
import json, re, socket, subprocess, time
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from typing import Literal
from auth import current_user
from audit import audit

router = APIRouter(prefix="/api/clock")

HELPER = "/usr/local/sbin/adminpanel-time"
SUDO = "/usr/bin/sudo"
TIMEDATECTL = "/usr/bin/timedatectl"
ENV = {"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LC_ALL": "C"}
LABEL = r"[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?"
HOST_RE = re.compile(LABEL + r"(\." + LABEL + r")*")
ZONE_RE = re.compile(r"[A-Za-z0-9_+-]+(/[A-Za-z0-9_+-]+){0,2}")


def tdc(*args):
    try:
        r = subprocess.run([TIMEDATECTL, *args], capture_output=True, text=True, timeout=10, env=ENV, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r.stdout if r.returncode == 0 else None


def props():
    out = {}
    for line in (tdc("show") or "").splitlines():
        k, _, v = line.partition("=")
        out[k] = v
    return out


def zones():
    return sorted(z for z in (tdc("list-timezones") or "").split() if ZONE_RE.fullmatch(z))


@router.get("")
def status(user: str = Depends(current_user)):
    p = props()
    try:
        import clockhealth
        health = clockhealth.info()
    except Exception:
        health = None
    try:
        import clockhealth
        chrony = clockhealth.chrony_list() if (health or {}).get("service") == "chrony" else []
    except Exception:
        chrony = []
    return {"available": bool(p), "now": int(time.time()), "timezone": p.get("Timezone", ""), "health": health,
            "servers": own_servers(), "chrony": chrony,                                  # 7.9.35
            "ntp": p.get("NTP") == "yes", "can_ntp": p.get("CanNTP") == "yes", "synced": p.get("NTPSynchronized") == "yes",
            "rtc_local": p.get("LocalRTC") == "yes", "hostname": socket.gethostname(), "zones": zones()}


def own_servers():
    """7.9.35: the panel's own time servers, beside the system's: {service, servers, where}, or None."""
    try:
        r = subprocess.run([SUDO, "-n", HELPER, "servers", "show"], capture_output=True, text=True, timeout=15, env=ENV, stdin=subprocess.DEVNULL)
        return json.loads(r.stdout) if r.returncode == 0 else None
    except (subprocess.TimeoutExpired, ValueError, OSError):
        return None


def call(request, user, event, target, *args):
    try:
        r = subprocess.run([SUDO, "-n", HELPER, *args], capture_output=True, text=True, timeout=45, env=ENV,
                           stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        raise HTTPException(504, "The helper took too long to answer")
    audit(user, request.client.host, event, target=target, ok=(r.returncode == 0), **({} if r.returncode == 0 else {"error": (r.stderr or r.stdout).strip()[:200]}))
    if r.returncode != 0:
        raise HTTPException(400, ((r.stderr or r.stdout).strip() or "The helper failed")[:300])
    return status(user)


class Zone(BaseModel):
    timezone: str = Field(min_length=1, max_length=64, pattern=ZONE_RE.pattern)


class Ntp(BaseModel):
    ntp: Literal["on", "off"]


class Host(BaseModel):
    hostname: str = Field(min_length=1, max_length=253)


@router.post("/timezone")
def set_zone(body: Zone, request: Request, user: str = Depends(current_user)):
    return call(request, user, "clock_timezone", body.timezone, "timezone", body.timezone)


@router.post("/ntp")
def set_ntp(body: Ntp, request: Request, user: str = Depends(current_user)):
    return call(request, user, "clock_ntp", body.ntp, "ntp", body.ntp)


@router.post("/hostname")
def set_host(body: Host, request: Request, user: str = Depends(current_user)):
    name = body.hostname.strip().lower()
    if not HOST_RE.fullmatch(name):
        raise HTTPException(400, "A hostname uses lower-case letters, digits and hyphens, in parts of up to 63 characters")
    return call(request, user, "clock_hostname", name, "hostname", name)


@router.post("/resync")
def resync(request: Request, user: str = Depends(current_user)):
    """6.65.0: restart network time (and with chrony, step the clock to the servers' time at once)."""
    return call(request, user, "clock_resync", "-", "resync")


class Servers(BaseModel):
    servers: list[str] = Field(default_factory=list, max_length=5)


@router.post("/servers")
def set_servers(body: Servers, request: Request, user: str = Depends(current_user)):
    """7.9.35: use these time servers beside the system's own (plain NTP, UDP port 123), or with none, go back to the
    system's own only. Administrators only (roles.ADMIN_WRITE). The helper checks every name."""
    names = [n.strip().lower() for n in body.servers if n.strip()]
    for n in names:
        if len(n) > 253 or not re.fullmatch(r"[a-z0-9.:-]+", n):
            raise HTTPException(400, f"{n[:60]} is not a host name or an address")
    if names:
        return call(request, user, "clock_servers", " ".join(names)[:200], "servers", "set", *names)
    return call(request, user, "clock_servers", "the system's own", "servers", "clear")


@router.post("/from-rtc")
def from_rtc(request: Request, user: str = Depends(current_user)):
    """6.65.0: set the clock from the hardware clock; the helper refuses while network time has synchronized it."""
    return call(request, user, "clock_from_rtc", "-", "from-rtc")


# ---- 7.9.70: fix a clock that is far off ----
FIX_MIN = 60          # seconds: closer than this, nothing is changed (a page shows the offer only past 2 minutes)


class Fix(BaseModel):
    now: int = Field(ge=1704067200000, le=4102444800000)   # the browser's clock, milliseconds since 1970 (2024 to 2100)


@router.post("/fix")
def fix(body: Fix, request: Request, user: str = Depends(current_user)):
    """Set this machine's clock to the administrator's browser clock, turn network time on, and save the time to the
    hardware clock. Every page compares the two clocks and offers this when they differ by more than 2 minutes
    (static/clockfix.js), because a clock hours off breaks package updates ("Release file is not valid yet"), sign-in
    codes and certificates, and network time alone may not fix it (no time service, or the hardware clock is wrong too).
    Administrators only (roles.ADMIN_WRITE). The helper checks the time again and sets it through a systemd job."""
    target = body.now / 1000
    off = target - time.time()
    if abs(off) < FIX_MIN:
        raise HTTPException(409, "This machine's clock is already within a minute of your computer's; nothing was changed.")
    try:
        r = subprocess.run([SUDO, "-n", HELPER, "fix", str(int(round(target)))], capture_output=True, text=True, timeout=60,
                           env=ENV, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        raise HTTPException(504, "The helper took too long to answer")
    ok = r.returncode == 0
    audit(user, request.client.host, "clock_fix", target=f"{'+' if off > 0 else '-'}{abs(int(off))} s", ok=ok,
          **({} if ok else {"error": (r.stderr or r.stdout).strip()[:200]}))
    if not ok:
        raise HTTPException(400, ((r.stderr or r.stdout).strip() or "The helper failed")[:300])
    try:
        out = json.loads(r.stdout)
    except ValueError:
        out = {}
    return {"ok": True, "offset": int(round(off)), "ntp": out.get("ntp", ""), "service": out.get("service", ""), "rtc": bool(out.get("rtc"))}
