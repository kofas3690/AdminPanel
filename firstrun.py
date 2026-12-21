"""Help for new users (7.9.65): a short tour of each page the first time it is opened, and a "Set up this server"
checklist on the Overview. Both can be turned off, by each panel user for themselves.

Per panel user (PersistentDict "firstrun"): {"enabled": bool, "seen": [page names], "setup_hidden": bool, "asked": bool}.
- GET  /api/firstrun                    the user's own state
- PUT  /api/firstrun {enabled}          tours and the checklist on or off
- POST /api/firstrun/seen {page}        a page's tour was shown (finished or skipped)
- POST /api/firstrun/reset              show every tour again
- PUT  /api/firstrun/setup {hidden}     hide or show the checklist
- POST /api/firstrun/asked              the "New: page tours" question was answered
- GET  /api/setup                       the checklist: what is set up on this server, each with where to do it
Every role may use these: they change nothing on the server, only what this user sees. The phone app (0.72.0) reads
the checklist through /api/mobile/v1/setup (mobilefirstrun.py)."""
import re, threading, time
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from auth import current_user
from store import PersistentDict

router = APIRouter(prefix="/api/firstrun")
setup_router = APIRouter(prefix="/api/setup")
db = PersistentDict("firstrun")
PAGE = re.compile(r"^[a-z0-9_-]{1,40}$")
MAX_SEEN = 200
_lock = threading.Lock()


def state(user):
    s = db.get(user) or {}
    return {"enabled": s.get("enabled", True), "seen": list(s.get("seen") or []), "setup_hidden": bool(s.get("setup_hidden")),
            "asked": bool(s.get("asked"))}


def _change(user, **kw):
    with _lock:
        s = state(user)
        s.update(kw)
        db[user] = s
        return s


@router.get("")
def get(user: str = Depends(current_user)):
    return state(user)


class Enabled(BaseModel):
    enabled: bool


@router.put("")
def set_enabled(body: Enabled, user: str = Depends(current_user)):
    return _change(user, enabled=body.enabled, asked=True)


class Seen(BaseModel):
    page: str = Field(max_length=40)


@router.post("/seen")
def seen(body: Seen, user: str = Depends(current_user)):
    if not PAGE.match(body.page):
        raise HTTPException(400, "Not a page name")
    s = state(user)
    if body.page not in s["seen"]:
        s["seen"] = (s["seen"] + [body.page])[-MAX_SEEN:]
    return _change(user, seen=s["seen"])


@router.post("/reset")
def reset(user: str = Depends(current_user)):
    return _change(user, seen=[], enabled=True, setup_hidden=False, asked=True)


class Hidden(BaseModel):
    hidden: bool


@router.put("/setup")
def setup_hidden(body: Hidden, user: str = Depends(current_user)):
    return _change(user, setup_hidden=body.hidden)


@router.post("/asked")
def asked(user: str = Depends(current_user)):
    return _change(user, asked=True)


# ---- the checklist: what is set up on this server. Each check is cheap or cached, and a check that cannot tell says
# so (done None) instead of guessing.

KEEP = 60
_cache = {"t": 0, "v": None}


def _alerts():
    import mailer, chatalerts
    m = mailer.get()
    mail = bool(m.get("enabled") and m.get("host") and m.get("to"))
    chat = [k for k, v in chatalerts.get().items() if isinstance(v, dict) and v.get("enabled")]
    if mail or chat:
        how = (["email"] if mail else []) + chat
        return True, "Alerts are sent by " + ", ".join(how) + "."
    return False, "Nobody is told when a disk fills up or a service fails, unless they look at the panel."


def _backups():
    import backupcheck
    b = backupcheck.brief()
    if b is None:
        return None, "The backup settings could not be read."
    if b.get("schedule") in ("daily", "weekly"):
        last = b.get("last") if isinstance(b.get("last"), dict) else None
        return True, f"A {b['schedule']} backup is set" + (", and the last one worked." if last and last.get("ok") else ".")
    return False, "No backup runs by itself: one mistake or a failed disk can lose this server's settings and files."


def _updates():
    import autoupdates, json
    d = json.loads(autoupdates.run("status").stdout)
    if d.get("enabled"):
        return True, "Security updates install by themselves."
    return False, "Security updates wait until someone installs them."


def _firewall():
    import firewall
    out = firewall.run("status").stdout
    on = bool(re.search(r"^Status:\s*active", out, re.M)) or "running" in out
    return (True, "The firewall is on.") if on else (False, "The firewall is off: every port that a program opens can be reached.")


def _hangguard():
    import hangguard, mobilehangguard
    v = mobilehangguard.phone_view(hangguard.status())
    if not v["todo"]:
        return True, "The server is protected from freezing, and restarts by itself after a crash."
    names = [p["title"].lower() for p in v["protections"] if p["id"] in v["todo"]]
    return False, "Not on yet: " + "; ".join(names) + "."


def _phone(user):
    import mobile
    d = mobile.load()
    mine = [p for p in d.get("phones", {}).values() if p.get("user") == user]
    if mine:
        return True, f"{len(mine)} phone{'s' if len(mine) != 1 else ''} paired with your account."
    return False, "With the phone app you see alerts, graphs and services, and can act, from anywhere."


def _uptime():
    import uptime
    n = len(list(uptime.monitors.items()))
    if n:
        return True, f"{n} monitor{'s' if n != 1 else ''} check{'s' if n == 1 else ''} your websites and services."
    return False, "Nothing checks that your websites and services answer, from this server's side."


def _vpn():
    import network
    d = network.net_state()
    if (d.get("state") or {}).get("wireguard", {}).get(network.EASY_IFACE):
        return True, "The Quick VPN is set up: the panel can be reached privately."
    return False, "Optional: reach the panel and your other servers privately, without opening them to the internet."


ITEMS = [
    ("alerts", "Get alerts by email or chat", "/alerts.html", _alerts, False),
    ("backups", "Back up this server", "/backups.html", _backups, False),
    ("updates", "Install security updates automatically", "/autoupdates.html", _updates, False),
    ("firewall", "Turn on the firewall", "/firewall.html", _firewall, False),
    ("hangguard", "Keep the server from freezing", "/hangguard.html", _hangguard, False),
    ("phone", "Pair the phone app", "/panel.html#phones", _phone, True),
    ("uptime", "Watch your websites and services", "/uptime.html", _uptime, True),
    ("vpn", "Set up the Quick VPN", "/vpn.html", _vpn, True),
]


def _server_checks(now):
    with _lock:
        if _cache["v"] is not None and now - _cache["t"] < KEEP:
            return _cache["v"]
    out = {}
    for iid, _, _, fn, _ in ITEMS:
        if iid == "phone":
            continue
        try:
            out[iid] = fn()
        except Exception:
            out[iid] = (None, "This could not be checked just now.")
    with _lock:
        _cache.update(t=now, v=out)
    return out


def checklist(user, now=None):
    now = now or time.time()
    server = _server_checks(now)
    items = []
    for iid, title, link, fn, optional in ITEMS:
        if iid == "phone":
            try:
                done, detail = fn(user)
            except Exception:
                done, detail = None, "This could not be checked just now."
        else:
            done, detail = server[iid]
        items.append({"id": iid, "title": title, "done": done, "detail": detail, "link": link, "optional": optional})
    need = [i for i in items if not i["optional"]]
    return {"items": items, "done": sum(1 for i in need if i["done"]), "total": len(need)}


def forget():
    """After a change on one of the pages, the next look checks again."""
    with _lock:
        _cache["v"] = None


@setup_router.get("")
def setup(fresh: bool = False, user: str = Depends(current_user)):
    if fresh:
        forget()
    return checklist(user)
