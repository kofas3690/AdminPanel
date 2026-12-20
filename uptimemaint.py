"""Maintenance windows for the Uptime monitors (7.9.49), in the manner of Uptime Kuma.

During a window its monitors are not checked and raise no "is down" alert: an update, a reboot or a move takes a
website down on purpose, and that should not page anyone or count against its uptime. A window is
  now     from now, for some minutes (at most a week)
  once    from a start to an end (at most 30 days long)
  weekly  on chosen days of the week, at a time of day (this server's clock), for some minutes (at most a day)
and covers chosen monitors, or all of them (an empty list: monitors added later too). "End now" ends a window early;
for a weekly one it ends only this time. After a window its monitors start afresh: checked at once, their failures
before it forgotten. No heartbeats are recorded during one, so it does not count in the uptime; the history chart
shows it as a band (periods()). Everyone may look; administrators add, end and remove windows (roles.py, /api/uptime).

7.9.51: the whole-server maintenance (mobilemaint.py, 6.8.0, started from the phone) counts too. While a server window
that holds alerts is on, every monitor is in maintenance: the server that runs the checks may be restarting, and its
alerts are held anyway. Such a window is listed here under an id of its own (SERVER_PREFIX and its number in hex) and
can be ended, or cancelled before it starts, from here; it is made and changed on the phone.
"""
import datetime, re, secrets, threading, time
from typing import List, Literal, Optional
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from audit import audit
from auth import current_user
import store

router = APIRouter(prefix="/api/uptime/maintenance")

windows = store.PersistentDict("uptime_maintenance")
MAX_WINDOWS = 50
ID_RE = re.compile(r"[0-9a-f]{12}")
MID_RE = re.compile(r"[0-9a-f]{12}")
HM_RE = re.compile(r"([01]\d|2[0-3]):([0-5]\d)")
DAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
SERVER_PREFIX = "fffff"                       # + 7 hex digits: a whole-server window (mobilemaint.py) in this list
_lock = threading.Lock()


class Window(BaseModel):
    title: str = Field(min_length=1, max_length=60)
    kind: Literal["now", "once", "weekly"]
    monitors: List[str] = Field(default_factory=list, max_length=50)    # empty: every monitor
    minutes: int = Field(60, ge=5, le=7 * 1440)                          # now and weekly
    start: Optional[int] = None                                          # once (Unix seconds)
    end: Optional[int] = None
    days: List[int] = Field(default_factory=list, max_length=7)          # weekly: 0 Monday ... 6 Sunday
    at: str = Field("", max_length=5)                                    # weekly: HH:MM, this server's clock


def clean(w: Window, now=None):
    """The window as stored, or a 400 saying what is wrong."""
    import uptime
    now = int(now or time.time())
    title = re.sub(r"[\x00-\x1f\x7f]", "", w.title).strip()
    if not title:
        raise HTTPException(400, "Give it a name.")
    mons = []
    for mid in w.monitors:
        if not MID_RE.fullmatch(mid) or uptime.monitors.get(mid) is None:
            raise HTTPException(400, "One of the monitors no longer exists. Reload the page.")
        if mid not in mons:
            mons.append(mid)
    out = {"title": title, "monitors": mons}
    if w.kind == "now":
        return {**out, "kind": "once", "start": now, "end": now + w.minutes * 60}
    if w.kind == "once":
        if w.start is None or w.end is None:
            raise HTTPException(400, "Give it a start and an end.")
        if w.end <= w.start:
            raise HTTPException(400, "It must end after it starts.")
        if w.end - w.start > 30 * 86400:
            raise HTTPException(400, "A window is at most 30 days long.")
        if w.end <= now:
            raise HTTPException(400, "That time is already over.")
        if w.start > now + 365 * 86400:
            raise HTTPException(400, "It must start within a year.")
        return {**out, "kind": "once", "start": int(w.start), "end": int(w.end)}
    days = sorted({d for d in w.days if 0 <= d <= 6})
    if not days or len(days) != len(set(w.days)):
        raise HTTPException(400, "Choose the days of the week.")
    if not HM_RE.fullmatch(w.at or ""):
        raise HTTPException(400, "Give the time of day as HH:MM.")
    if w.minutes > 1440:
        raise HTTPException(400, "A weekly window is at most a day long (1440 minutes).")
    return {**out, "kind": "weekly", "days": days, "at": w.at, "minutes": w.minutes}


def _occurrence(w, day):
    """A weekly window's start on a date (this server's clock), as Unix seconds; daylight saving time is followed."""
    h, m = map(int, w["at"].split(":"))
    return int(time.mktime((day.year, day.month, day.day, h, m, 0, 0, 0, -1)))


def occurrences(w, t0, t1):
    """The (start, end) of a window's times that overlap t0 to t1, oldest first, shortened by "End now"."""
    out = []
    if w["kind"] == "once":
        s, e = w["start"], min(w["end"], w.get("ended") or w["end"])
        if s < t1 and e > t0 and e > s:
            out.append((s, e))
        return out
    cut = w.get("cut") or {}
    day = datetime.date.fromtimestamp(t0) - datetime.timedelta(days=1)
    last = datetime.date.fromtimestamp(t1)
    while day <= last:
        if day.weekday() in w["days"]:
            s = _occurrence(w, day)
            e = s + w["minutes"] * 60
            e = min(e, cut.get(str(s), e))
            if s < t1 and e > t0 and e > s:
                out.append((s, e))
        day += datetime.timedelta(days=1)
    return out


def current(w, now=None):
    """(start, end) of the time a window is in now, or None."""
    now = int(now or time.time())
    o = occurrences(w, now, now + 1)
    return o[0] if o else None


def upcoming(w, now=None):
    """(start, end) of a window's next time, within 8 days for a weekly one, or None."""
    now = int(now or time.time())
    o = [x for x in occurrences(w, now, now + 8 * 86400 if w["kind"] == "weekly" else max(now + 1, w.get("end", now) + 1)) if x[0] > now]
    return o[0] if o else None


def covers(w, mid):
    return not w["monitors"] or mid in w["monitors"]


# ---- the whole-server maintenance (mobilemaint.py, 7.9.51) -----------------------------------------------------------

def server_id(n):
    return SERVER_PREFIX + format(int(n), "07x")


def server_number(wid):
    return int(wid[len(SERVER_PREFIX):], 16) if wid.startswith(SERVER_PREFIX) and ID_RE.fullmatch(wid) else None


def _server_rows(t0, t1):
    """Whole-server windows that hold alerts and overlap t0 to t1 (cancelled ones never happened): [row]."""
    try:
        import mobilemaint
        rows = [mobilemaint._row(r) for r in mobilemaint.q(
            f"SELECT {mobilemaint.COLS} FROM maint WHERE mute=1 AND start < ? AND end > ? ORDER BY start", (int(t1), int(t0)))]  # nosec B608: COLS is a fixed module constant; times are bound
    except Exception:
        return []
    out = []
    for w in rows:
        end = w["end"] if w["ended"] is None else w["ended"]
        if end > w["start"] and end > t0:
            out.append({**w, "until": end})
    return out


def _server_window(w):
    reason = w.get("reason") or ""
    return {"title": "Whole server" + (f": {reason}" if reason else ""), "kind": "server", "monitors": [], "start": w["start"],
            "end": w["until"], "by": w.get("owner", ""), "server": w["id"]}


def server_active(now=None):
    now = int(now or time.time())
    w = next((x for x in _server_rows(now, now + 1) if x["start"] <= now < x["until"]), None)
    return (server_id(w["id"]), _server_window(w), w["until"]) if w else None


def active_for(mid, now=None):
    """The window a monitor is in now: (id, window, end), the one ending last; or None."""
    best = server_active(now)
    for wid, w in windows.items():
        if not covers(w, mid):
            continue
        c = current(w, now)
        if c and (best is None or c[1] > best[2]):
            best = (wid, w, c[1])
    return best


def periods(mid, t0, t1):
    """The times a monitor was (or will be) in maintenance between t0 and t1, merged: [[start, end]] (the history chart)."""
    spans = sorted([x for _, w in windows.items() if covers(w, mid) for x in occurrences(w, t0, t1)]
                   + [(w["start"], w["until"]) for w in _server_rows(t0, t1)])
    out = []
    for s, e in spans:
        s, e = max(s, int(t0)), min(e, int(t1))
        if out and s <= out[-1][1]:
            out[-1][1] = max(out[-1][1], e)
        else:
            out.append([s, e])
    return out


def describe(w):
    if w["kind"] in ("once", "server"):
        return None
    ds = w["days"]
    days = "every day" if len(ds) == 7 else "weekdays" if ds == [0, 1, 2, 3, 4] else "weekends" if ds == [5, 6] else ", ".join(DAYS[d] for d in ds)
    m = w["minutes"]
    return f"{days} at {w['at']} for " + (f"{m // 60} h" + (f" {m % 60} min" if m % 60 else "") if m >= 60 else f"{m} min")


def server_view(w, now):
    sw = _server_window(w)
    on = w["start"] <= now < w["until"]
    return {"id": server_id(w["id"]), "title": sw["title"], "kind": "server", "monitors": [], "names": [], "all": True,
            "start": w["start"], "end": w["until"], "days": None, "at": None, "minutes": None,
            "every": "every monitor, and every alert is held", "active": on, "until": w["until"] if on else None,
            "next": None if on else [w["start"], w["until"]], "over": False, "by": w.get("owner", ""), "server": True}


def view(wid, w, now=None):
    import uptime
    now = int(now or time.time())
    c, nx = current(w, now), upcoming(w, now)
    over = w["kind"] == "once" and not c and not nx
    names = [x["name"] for x in (uptime.monitors.get(m) for m in w["monitors"]) if x]
    return {"id": wid, "title": w["title"], "kind": w["kind"], "monitors": w["monitors"], "names": names, "all": not w["monitors"],
            "start": w.get("start"), "end": min(w.get("end") or 0, w.get("ended") or w.get("end") or 0) or None,
            "days": w.get("days"), "at": w.get("at"), "minutes": w.get("minutes"), "every": describe(w),
            "active": bool(c), "until": c[1] if c else None, "next": list(nx) if nx else None, "over": over, "by": w.get("by", "")}


def _prune(now=None):
    """Once-windows over for more than 30 days go; a weekly window's record of cut times keeps the last 31 days."""
    now = int(now or time.time())
    for wid, w in windows.items():
        if w["kind"] == "once" and min(w["end"], w.get("ended") or w["end"]) < now - 30 * 86400:
            windows.pop(wid)
        elif w["kind"] == "weekly" and w.get("cut"):
            cut = {k: v for k, v in w["cut"].items() if int(k) > now - 31 * 86400}
            if cut != w["cut"]:
                windows[wid] = {**w, "cut": cut}


# ---- the API --------------------------------------------------------------------------------

def new_id():
    """A new window's id, never one that looks like a whole-server window's."""
    while True:
        wid = secrets.token_hex(6)
        if not wid.startswith(SERVER_PREFIX):
            return wid


def end_server(wid, user, ip, via):
    """Ends a whole-server window now, or cancels it before it starts (mobilemaint's own rules and audit)."""
    import mobilemaint
    n = server_number(wid)
    w = mobilemaint.get(n) if n is not None else None
    if not w:
        raise HTTPException(404, "No such maintenance window")
    now = int(time.time())
    st = mobilemaint.state_of(w, now)
    if st not in ("active", "scheduled"):
        raise HTTPException(409, "It is not on now.")
    mobilemaint.q("UPDATE maint SET ended=? WHERE id=?", (now, n))
    audit(user, ip, "maintenance_end", id=n, was=st, via=via, page="uptime")
    mobilemaint._nudge()
    return server_view({**mobilemaint.get(n), "until": now}, now) | {"active": False, "next": None, "over": True}


def _get(wid):
    if not ID_RE.fullmatch(wid):
        raise HTTPException(400, "Not a maintenance window")
    w = windows.get(wid)
    if not w:
        raise HTTPException(404, "No such maintenance window")
    return w


@router.get("")
def listing(user: str = Depends(current_user)):
    _prune()
    now = int(time.time())
    out = [view(wid, w, now) for wid, w in windows.items()] + [server_view(w, now) for w in _server_rows(now, now + 31 * 86400)]
    out.sort(key=lambda v: (not v["active"], v["over"], (v["next"] or [v["start"] or 0])[0]))
    return {"windows": out, "max": MAX_WINDOWS, "now": now, "tz": time.strftime("%Z")}


@router.post("")
def create(body: Window, request: Request, user: str = Depends(current_user)):
    w = clean(body)
    with _lock:
        if len(windows.items()) >= MAX_WINDOWS:
            raise HTTPException(400, f"At most {MAX_WINDOWS} maintenance windows.")
        wid = new_id()
        windows[wid] = {**w, "by": user, "created": int(time.time())}
    audit(user, request.client.host, "uptime_maintenance_add", target=w["title"], kind=w["kind"], monitors=len(w["monitors"]) or "all")
    return view(wid, windows.get(wid))


@router.post("/{wid}/end")
def end_now(wid: str, request: Request, user: str = Depends(current_user)):
    if server_number(wid) is not None:
        return end_server(wid, user, request.client.host, "browser")
    w = _get(wid)
    now = int(time.time())
    c = current(w, now)
    if not c:
        raise HTTPException(409, "It is not on now.")
    if w["kind"] == "once":
        windows[wid] = {**w, "ended": now}
    else:
        windows[wid] = {**w, "cut": {**(w.get("cut") or {}), str(c[0]): now}}
    audit(user, request.client.host, "uptime_maintenance_end", target=w["title"])
    return view(wid, windows.get(wid))


@router.delete("/{wid}")
def remove(wid: str, request: Request, user: str = Depends(current_user)):
    if server_number(wid) is not None:
        raise HTTPException(409, "A whole-server window is ended or cancelled, not removed.")
    w = _get(wid)
    windows.pop(wid)
    audit(user, request.client.host, "uptime_maintenance_remove", target=w["title"])
    return {"ok": True}
