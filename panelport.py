"""7.9.76: the panel's own port, changed from the web (Panel users page), administrators only, with password and code.

The change itself is adminpanel-setup's (through the root helper adminpanel-panelport): the same checks and the same
firewall handling as `sudo adminpanel-setup tls --port N`. After a move the old port keeps answering for 14 days, so
nobody is locked out when the new one cannot be reached from outside (a cloud firewall, a router's port forward):
  - a browser on the old address gets a banner with the new address (shell.js asks GET /api/panelport),
  - a phone sees `moved` in its summary and moves to the new port by itself (AdminPanel Mobile 0.75.4),
  - an administrator can stop the old port answering at any time (Close the old port), and the panel does it itself
    once the 14 days are over (a look every hour).
nginx tells the panel which port a request came in on (X-Panel-Port, set in the panel's site), so the panel knows a
request on the old port from one on the new.

7.9.84: who still uses the old port. Each signed-in request, phone call or check from another server that comes in on the
old port is noted (note(), called by the roles middleware), so an administrator sees before closing it what would be
cut off: which phones, which browsers (and whose), which other AdminPanel servers, from which address and when last.
Kept in data/panelport-old-users.json for the old port it belongs to, at most MAX_USERS entries."""
import ipaddress, json, os, subprocess, threading, time
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import Field
from audit import audit
from auth import current_user
from paneladmin import Step, step_up, need_admin
from paths import DATA

router = APIRouter(prefix="/api/panelport")
STATE = Path(os.environ.get("ADMINPANEL_STATE", "/var/lib/adminpanel"))
SUDO, HELPER = "/usr/bin/sudo", "/usr/local/sbin/adminpanel-panelport"
ENV = {"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LC_ALL": "C"}
CHECK_EVERY = 3600


def _int(v):
    return int(v) if isinstance(v, str) and v.isdigit() and 1 <= int(v) <= 65535 else None


def current():
    """The port the panel listens on, from adminpanel-setup's own record, or None."""
    try:
        return _int((STATE / "port").read_text().split()[0])
    except (OSError, IndexError):
        return None


def old(now=None):
    """(port, until) of the old port that still answers after a move, or None (none, or its time is over)."""
    try:
        parts = (STATE / "port-old").read_text().split()
    except OSError:
        return None
    if len(parts) != 2 or _int(parts[0]) is None or not parts[1].isdigit():
        return None
    until = int(parts[1])
    return (int(parts[0]), until) if until > (now or time.time()) else None


def expired(now=None):
    """True when an old port is recorded but its time is over (nginx still answers there until it is closed)."""
    return (STATE / "port-old").exists() and old(now) is None


def request_port(request):
    """The port this request came in on: nginx's X-Panel-Port, else the address the client used."""
    v = _int(request.headers.get("x-panel-port", ""))
    return v if v is not None else request.url.port


def moved_for(request):
    """{"port": NEW, "until": T} when this request came in on the old port after a move, else None."""
    o, cur = old(), current()
    if o is None or cur is None or o[0] == cur:
        return None
    return {"port": cur, "until": o[1]} if request_port(request) == o[0] else None


# ---- 7.9.84: who still uses the old port ----
USERS_FILE = DATA / "panelport-old-users.json"
MAX_USERS, SAVE_EVERY = 50, 30
VPN_NETS = [ipaddress.ip_network(f"10.{n}.0.0/24") for n in range(77, 100)]   # the Quick VPN's networks (network.EASY_SUBNETS)
_ulock = threading.Lock()
_users = {"port": None, "seen": {}, "loaded": False, "saved": 0.0, "dirty": False}
_oldcache = [0.0, None]


def _old_port():
    """The old port, looked up at most every 10 s, since every request asks."""
    now = time.time()
    if now - _oldcache[0] > 10:
        o = old(now)
        _oldcache[:] = [now, o[0] if o else None]
    return _oldcache[1]


def _header(scope, name):
    return next((v.decode("latin-1") for k, v in scope.get("headers", []) if k == name), "")


def _on_vpn(ip):
    try:
        a = ipaddress.ip_address(ip)
    except ValueError:
        return False
    return any(a in n for n in VPN_NETS)


def _load_users(port):
    """Called with _ulock held. Entries kept on disk for another old port (an earlier move) are dropped."""
    if not _users["loaded"]:
        _users["loaded"] = True
        try:
            d = json.loads(USERS_FILE.read_text())
            if isinstance(d, dict) and isinstance(d.get("seen"), dict):
                _users["port"], _users["seen"] = d.get("port"), d["seen"]
        except (OSError, ValueError):
            pass
    if _users["port"] != port:
        _users["port"], _users["seen"], _users["dirty"] = port, {}, True


def _save_users(force=False):
    """Called with _ulock held."""
    if not _users["dirty"] or (not force and time.time() - _users["saved"] < SAVE_EVERY):
        return
    try:
        tmp = USERS_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps({"port": _users["port"], "seen": _users["seen"]}))
        os.chmod(tmp, 0o600)
        tmp.replace(USERS_FILE)
        _users["saved"], _users["dirty"] = time.time(), False
    except OSError:
        pass


def note(scope, who, phone):
    """From the roles middleware, for every /api/ request: remembers it when it came in on the old port. who is the
    signed-in user ("" when not signed in), phone the paired phone ({id, user, ro}) or None. Cheap when it is not."""
    try:
        here = _int(_header(scope, b"x-panel-port"))
        if here is None:
            return
        port = _old_port()
        if port is None or here != port:
            return
        ip = (scope.get("client") or ("",))[0] or ""
        agent = _header(scope, b"user-agent")
        if phone:
            key, rec = "phone:" + phone["id"], {"kind": "phone", "phone": phone["id"], "user": phone["user"], "device": ""}
        elif agent.startswith("adminpanel-fleet"):
            key, rec = "server:" + ip, {"kind": "server", "user": "", "device": "Another AdminPanel server (Fleet or Quick VPN)"}
        else:
            from signin_hooks import device_of
            dev = device_of(agent)[:60]
            key, rec = f"browser:{who}|{dev}|{ip}", {"kind": "browser", "user": who or "", "device": dev}
        now = int(time.time())
        with _ulock:
            _load_users(port)
            seen = _users["seen"]
            r = seen.get(key)
            if r is None:
                if len(seen) >= MAX_USERS:
                    seen.pop(min(seen, key=lambda k: seen[k].get("last", 0)))
                r = seen[key] = {**rec, "ip": ip, "vpn": _on_vpn(ip), "first": now, "last": now, "count": 0}
                _users["dirty"] = True
                force = True
            else:
                force = False
                if r["last"] != now:
                    _users["dirty"] = True
            r["last"], r["ip"], r["vpn"] = now, ip, _on_vpn(ip)
            r["count"] = r.get("count", 0) + 1
            if r["kind"] == "browser" and who and not r.get("user"):
                r["user"] = who
            _save_users(force)
    except Exception:
        pass                            # noting must never break a request


def old_users(now=None):
    """What reached the old port, most recent first: [{kind, name, user, device, ip, vpn, first, last, count}].
    Empty when no old port answers."""
    o = old(now)
    if o is None:
        return []
    with _ulock:
        _load_users(o[0])
        _save_users()
        items = [dict(v) for v in _users["seen"].values()]
    names = {}
    if any(i["kind"] == "phone" for i in items):
        try:
            import mobile
            names = {pid: p.get("name", "") for pid, p in mobile.load()["phones"].items()}
        except Exception:
            names = {}
    out = []
    for i in sorted(items, key=lambda x: -x.get("last", 0)):
        if i["kind"] == "phone":
            if i.get("phone") not in names:
                continue                # unpaired since: it cannot come back
            name = names[i["phone"]] or "A phone"
        elif i["kind"] == "server":
            name = i["device"]
        else:
            name = i["device"] or "A browser"
        out.append({"kind": i["kind"], "name": name, "user": i.get("user", ""), "ip": i.get("ip", ""), "vpn": bool(i.get("vpn")),
                    "first": i.get("first"), "last": i.get("last"), "count": i.get("count", 0)})
    return out


def forget_users():
    with _ulock:
        _users["seen"], _users["dirty"] = {}, True
        _save_users(force=True)
    _oldcache[0] = 0.0


def helper(*args, timeout=260):
    import firewall
    firewall.forget()                   # 7.9.85: a move or close changes the firewall's rules
    try:
        r = subprocess.run([SUDO, "-n", HELPER, *args], capture_output=True, text=True, timeout=timeout, env=ENV, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        raise HTTPException(504, "The change took too long. Look at the panel's port from a terminal: cat /var/lib/adminpanel/port")
    if r.returncode != 0:
        raise HTTPException(400, ((r.stderr or r.stdout).strip() or "The helper failed")[:400])
    try:
        out = json.loads((r.stdout or "").strip().splitlines()[-1])
    except (ValueError, IndexError):
        out = {}
    return out if isinstance(out, dict) else {}


@router.get("")
def get_port(request: Request, user: str = Depends(current_user)):
    o = old()
    out = {"port": current(), "old": o[0] if o else None, "until": o[1] if o else None, "here": request_port(request),
           "moved": moved_for(request)}
    if is_admin(user):                  # 7.9.84: addresses and other people's names, for administrators only
        out["old_users"] = old_users()
    return out


def is_admin(user):
    try:
        need_admin(user)
        return True
    except HTTPException:
        return False


class Move(Step):
    port: int = Field(ge=1, le=65535)


@router.post("/move")
def move(body: Move, request: Request, user: str = Depends(current_user)):
    need_admin(user)
    step_up(request, user, body)
    was = current()
    if body.port == was:
        raise HTTPException(400, f"The panel already listens on port {body.port}.")
    try:
        out = helper("move", str(body.port))
    except HTTPException as e:
        audit(user, request.client.host, "panel_port_move", target=f"{was} -> {body.port}", ok=False, error=str(e.detail)[:200])
        raise
    audit(user, request.client.host, "panel_port_move", target=f"{was} -> {body.port}", ok=True)
    forget_users()
    notes = [str(n)[:300] for n in (out.get("notes") or []) if isinstance(n, str)][:8]
    return {"ok": True, "port": out.get("port"), "old": out.get("old"), "until": out.get("until"), "notes": notes}


class CloseOld(Step):
    pass


@router.post("/close-old")
def close_old(body: CloseOld, request: Request, user: str = Depends(current_user)):
    need_admin(user)
    step_up(request, user, body)
    o = old()
    if o is None and not expired():
        raise HTTPException(400, "No old port is answering.")
    if o is not None and request_port(request) == o[0]:
        raise HTTPException(400, f"You opened the panel on the old port {o[0]}. Open it on port {current()} first, so closing the old one does not cut you off.")
    helper("close-old")
    audit(user, request.client.host, "panel_port_close_old", target=str(o[0] if o else "-"), ok=True)
    forget_users()
    return {"ok": True, "port": current()}


def _watch():
    time.sleep(120)
    while True:
        try:
            if expired():
                r = subprocess.run([SUDO, "-n", HELPER, "close-old"], capture_output=True, text=True, timeout=260, env=ENV, stdin=subprocess.DEVNULL)
                audit("-", "-", "panel_port_close_old", target="14 days are over", ok=r.returncode == 0,
                      **({} if r.returncode == 0 else {"error": (r.stderr or r.stdout).strip()[:200]}))
                if r.returncode == 0:
                    forget_users()
        except Exception:
            pass                        # never let the watcher die; the next look tries again
        time.sleep(CHECK_EVERY)


def start_watcher():
    threading.Thread(target=_watch, name="panelport", daemon=True).start()
