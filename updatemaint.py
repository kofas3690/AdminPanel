"""Maintenance during updates (7.9.58): updates start a whole-server maintenance window (mobilemaint.py) by themselves.

While containers are recreated, packages are upgraded or services restarted, uptime monitors fail and alerts fire for a
few minutes, then clear. With this on, the panel holds them for the time of the update, as an administrator would by
starting a window by hand: nothing is lost (held alerts are recorded, and what is still wrong when the window ends is
sent then), monitors are paused, and the window is listed with the others, "by system".

Three sources, each switched on or off on the Alerts page (administrators; GET and PUT /api/maintenance/auto):
  * containers: the daily container and stack automatic updates (autoupdate.py), when they have something to update;
  * system: the machine's automatic system updates (apt-daily-upgrade.service, which runs unattended-upgrades; on
    Fedora and the RHEL family the panel's adminpanel-autoupdate.service), seen running for 30 seconds or more;
  * manual: updates an administrator starts (Update all on the phone; Software updates' Upgrade, adminpanel-apt-job.service).
    Off by default: the person is watching.
The window ends 2 minutes after the update finishes, so services have time to come back. If a window is on already
(started by hand or by another update), nothing new is started. A window never runs into a planned one: it is cut short
before it, and not started if less than 5 minutes would be left. A system update still running when its window is
about to end gets more time, up to 24 hours in all. Every start and end is in the audit log."""
import subprocess, threading, time
from fastapi import Depends, Request
from pydantic import BaseModel
from audit import audit
from auth import current_user
from store import PersistentDict
import mobilemaint

SOURCES = {
    "containers": "Container and stack automatic updates",
    "system": "Automatic system updates",
    "manual": "Updates started by an administrator",
}
DEFAULTS = {"containers": True, "system": True, "manual": False}
UNITS = {"system": ("apt-daily-upgrade.service", "adminpanel-autoupdate.service"), "manual": ("adminpanel-apt-job.service",)}
FIRST = {"system": 120, "manual": 90}   # minutes a unit's window is planned for; extended while it still runs
GRACE = 120                             # seconds after an update before its window ends
MIN_LEFT = 300                          # a window shorter than this is not started
EXTEND = 30 * 60
LONGEST = 24 * 3600
POLL = 15
SEEN = 2                                # polls in a row a unit must be running (30 s): a run with nothing to do starts nothing

SYSTEMCTL = "/usr/bin/systemctl"
ENV = {"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LC_ALL": "C"}
db = PersistentDict("update_maint")     # "cfg" -> {source: bool}; "open" -> {source: window id}
_lock = threading.Lock()


def settings():
    c = db.get("cfg") or {}
    return {k: bool(c.get(k, DEFAULTS[k])) for k in SOURCES}


def _open():
    return dict(db.get("open") or {})


def begin(source, minutes, now=None):
    """Start a window for this source, if it is switched on and none is on. Returns the window's id, or None."""
    if not settings().get(source):
        return None
    now = int(now or time.time())
    with _lock:
        if source in _open() or mobilemaint.active(now):
            return None
        end = now + int(minutes) * 60
        nxt = mobilemaint.q("SELECT MIN(start) FROM maint WHERE ended IS NULL AND start > ?", (now,))[0][0]
        if nxt is not None:
            end = min(end, nxt)
        if end - now < MIN_LEFT:
            return None
        wid = mobilemaint.q("INSERT INTO maint (start, end, reason, mute, owner, created) VALUES (?,?,?,?,?,?) RETURNING id",
                            (now, end, SOURCES[source] + " (started by the panel)", 1, "system", now))[0][0]
        o = _open(); o[source] = wid; db["open"] = o
    audit("system", "-", "maintenance_start", id=wid, minutes=round((end - now) / 60), mute=True, start=now, auto=source)
    mobilemaint._nudge()
    return wid


def finish(source, now=None, grace=GRACE):
    """The update is over: its window ends after the grace time (never later than it was planned to)."""
    now = int(now or time.time())
    with _lock:
        o = _open()
        wid = o.pop(source, None)
        db["open"] = o
    if wid is None:
        return None
    w = mobilemaint.get(wid)
    if not w or mobilemaint.state_of(w, now) != "active":
        return None                     # ended by hand, or over already
    end = min(w["end"], now + grace)
    mobilemaint.q("UPDATE maint SET end=? WHERE id=? AND ended IS NULL", (end, wid))
    audit("system", "-", "maintenance_end", id=wid, was="active", auto=source, ends=end)
    mobilemaint._nudge()
    return wid


def extend(source, now=None):
    """A unit still running near its window's end: 30 minutes more, up to 24 hours, never into a planned window."""
    now = int(now or time.time())
    wid = _open().get(source)
    w = mobilemaint.get(wid) if wid is not None else None
    if not w or mobilemaint.state_of(w, now) != "active" or w["end"] - now > 600:
        return None
    end = min(w["end"] + EXTEND, w["start"] + LONGEST)
    nxt = mobilemaint.q("SELECT MIN(start) FROM maint WHERE ended IS NULL AND start > ? AND id != ?", (now, wid))[0][0]
    if nxt is not None:
        end = min(end, nxt)
    if end <= w["end"]:
        return None
    mobilemaint.q("UPDATE maint SET end=? WHERE id=? AND ended IS NULL", (end, wid))
    audit("system", "-", "maintenance_extend", id=wid, auto=source, ends=end)
    return end


def unit_active(name):
    try:
        r = subprocess.run([SYSTEMCTL, "show", "-p", "ActiveState", "--value", name], capture_output=True, text=True,
                           timeout=10, env=ENV, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired):
        return None                     # cannot tell
    return r.stdout.strip() in ("active", "activating", "deactivating", "reloading")


_seen = {s: 0 for s in UNITS}


def look(now=None, active=unit_active):
    """One look at the update units: start, extend or end their windows."""
    for source, units in UNITS.items():
        states = [active(u) for u in units]
        if any(s is None for s in states) and not any(states):
            continue                    # cannot tell: change nothing
        running = any(states)
        _seen[source] = _seen[source] + 1 if running else 0
        if running:
            if source in _open():
                extend(source, now)
            elif _seen[source] >= SEEN:
                begin(source, FIRST[source], now)
        elif source in _open():
            finish(source, now)


def watcher():
    time.sleep(30)
    while True:
        try:
            look()
        except Exception as e:          # keep the loop alive whatever happens
            audit("system", "-", "update_maintenance_failed", error=str(e)[:300])
        time.sleep(POLL)


def start_watcher():
    threading.Thread(target=watcher, name="update-maintenance", daemon=True).start()


class Holding:
    """`with Holding("containers", minutes):` around an update run in the panel itself."""
    def __init__(self, source, minutes):
        self.source, self.minutes = source, minutes

    def __enter__(self):
        try:
            begin(self.source, self.minutes)
        except Exception as e:          # an update is never stopped by its maintenance window
            audit("system", "-", "update_maintenance_failed", error=str(e)[:300])
        return self

    def __exit__(self, *exc):
        try:
            finish(self.source)
        except Exception as e:
            audit("system", "-", "update_maintenance_failed", error=str(e)[:300])
        return False


class Settings(BaseModel):
    containers: bool
    system: bool
    manual: bool


# ---- the phone (7.9.59): the same switches; features.maintenance_auto, contract section 48 ----

from mobileapi import router as phone, reply, require, idempotent


@phone.get("/maintenance/auto")
def phone_get(request: Request, user: str = Depends(current_user)):
    require(request, user, "view")
    return reply(request, view())


@phone.post("/maintenance/auto")
def phone_set(body: Settings, request: Request, user: str = Depends(current_user)):
    """Change the switches from the phone: capability maintenance (administrators, never a read-only phone) and an
    Idempotency-Key. Answers with the same body as the GET."""
    require(request, user, "maintenance")
    ph = getattr(request.state, "phone", None) or {}

    def make():
        before = settings()
        db["cfg"] = body.model_dump()
        changed = {k: v for k, v in body.model_dump().items() if before.get(k) != v}
        if changed:
            audit(user, request.client.host, "maintenance_auto", phone=ph.get("id", ""), **changed)
        return 200, view()
    return idempotent(request, user, "maintenance_auto", body.model_dump(), make)


# ---- the web: the switches, on the Alerts page's Maintenance section (administrators: roles.py, /api/maintenance) ----

def view(now=None):
    now = int(now or time.time())
    o = _open()
    cfg = settings()
    out = []
    for k, title in SOURCES.items():
        w = mobilemaint.get(o[k]) if k in o else None
        out.append({"id": k, "title": title, "on": cfg[k],
                    "window": mobilemaint.window_view(w, now) if w and mobilemaint.state_of(w, now) == "active" else None})
    return {"sources": out}


@mobilemaint.web.get("/auto")
def web_get(user: str = Depends(current_user)):
    return view()


@mobilemaint.web.put("/auto")
def web_put(body: Settings, request: Request, user: str = Depends(current_user)):
    before = settings()
    db["cfg"] = body.model_dump()
    changed = {k: v for k, v in body.model_dump().items() if before.get(k) != v}
    if changed:
        audit(user, request.client.host, "maintenance_auto", **changed)
    return view()
