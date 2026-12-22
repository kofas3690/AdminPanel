"""7.9.76: the panel's own port, changed from the web (Panel users page), administrators only, with password and code.

The change itself is adminpanel-setup's (through the root helper adminpanel-panelport): the same checks and the same
firewall handling as `sudo adminpanel-setup tls --port N`. After a move the old port keeps answering for 14 days, so
nobody is locked out when the new one cannot be reached from outside (a cloud firewall, a router's port forward):
  - a browser on the old address gets a banner with the new address (shell.js asks GET /api/panelport),
  - a phone sees `moved` in its summary and moves to the new port by itself (AdminPanel Mobile 0.75.4),
  - an administrator can stop the old port answering at any time (Close the old port), and the panel does it itself
    once the 14 days are over (a look every hour).
nginx tells the panel which port a request came in on (X-Panel-Port, set in the panel's site), so the panel knows a
request on the old port from one on the new."""
import json, os, subprocess, threading, time
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import Field
from audit import audit
from auth import current_user
from paneladmin import Step, step_up, need_admin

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


def helper(*args, timeout=260):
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
    return {"port": current(), "old": o[0] if o else None, "until": o[1] if o else None, "here": request_port(request),
            "moved": moved_for(request)}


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
    return {"ok": True, "port": current()}


def _watch():
    time.sleep(120)
    while True:
        try:
            if expired():
                r = subprocess.run([SUDO, "-n", HELPER, "close-old"], capture_output=True, text=True, timeout=260, env=ENV, stdin=subprocess.DEVNULL)
                audit("-", "-", "panel_port_close_old", target="14 days are over", ok=r.returncode == 0,
                      **({} if r.returncode == 0 else {"error": (r.stderr or r.stdout).strip()[:200]}))
        except Exception:
            pass                        # never let the watcher die; the next look tries again
        time.sleep(CHECK_EVERY)


def start_watcher():
    threading.Thread(target=_watch, name="panelport", daemon=True).start()
