"""Hang guard (7.9.48): what keeps this server from freezing, and how its last boot ended.

A small server that runs out of memory can stop answering altogether (no SSH, no panel, a failed instance status check
at the cloud provider) until someone restarts it. Three things help, each with a switch on the page:
  * earlyoom ends the biggest program before memory runs out (never SSH, systemd, nginx or the panel);
  * restart by itself after a kernel crash or a processor stuck in the kernel (kernel.panic, panic_on_oops,
    softlockup_panic: the Kernel settings page's own helper sets them);
  * keep the journal across restarts, so the log of the boot that froze is still there to read.
Swap, on its own page, is shown too. After a boot that ended without shutting down, the page and an alert say when
it stopped and what the log shows (out of memory, a lockup, a kernel error), with a link to the logs of that moment.

Reading is for every signed-in user; the switches are for administrators (roles.ADMIN_WRITE).
"""
import json, subprocess, threading, time
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from auth import current_user
from audit import audit
import sysctl

router = APIRouter(prefix="/api/hangguard")

HELPER = "/usr/local/sbin/adminpanel-hangguard"
SUDO = "/usr/bin/sudo"
ENV = {"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LC_ALL": "C"}
PROC = "/proc/sys"
RESTART = {"kernel.panic": (10, 0), "kernel.panic_on_oops": (1, 0), "kernel.softlockup_panic": (1, 0)}   # key: (on, off)
CACHE_SECONDS = 600
ALERT_DAYS = 7
SIGN_WORDS = {"memory": "the server ran out of memory", "lockup": "a processor was stuck in the kernel",
              "hung": "a task was blocked for minutes", "kernel": "the kernel hit an error", "disk": "the disk reported errors"}
_lock = threading.Lock()
_cache = {"t": 0.0, "v": None}


def run(*args):
    try:
        r = subprocess.run([SUDO, "-n", HELPER, *args], capture_output=True, text=True, errors="replace", timeout=90,
                           env=ENV, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        raise HTTPException(504, "The hang guard helper took too long")
    if r.returncode != 0:
        raise HTTPException(400, ((r.stderr or r.stdout).strip() or "The hang guard helper failed")[:300])
    return r


def kernel(key):
    try:
        with open(f"{PROC}/{key.replace('.', '/')}") as f:
            return int(f.read().split()[0])
    except (OSError, ValueError, IndexError):
        return None


def restart_state():
    vals = {k: kernel(k) for k in RESTART}
    on = vals["kernel.panic"] is not None and vals["kernel.panic"] > 0 and vals["kernel.panic_on_oops"] == 1
    return {"on": on, "values": vals, "lockup": vals["kernel.softlockup_panic"] == 1}


def status(fresh=False):
    with _lock:
        if not fresh and _cache["v"] is not None and time.time() - _cache["t"] < CACHE_SECONDS:
            return _cache["v"]
    v = json.loads(run("status").stdout)
    v["restart"] = restart_state()
    v["verdict"] = verdict(v)
    with _lock:
        _cache.update(t=time.time(), v=v)
    return v


def verdict(v):
    """The last boot in words: None when it ended cleanly or cannot be known."""
    lb = v.get("last_boot") or {}
    if not lb.get("known") or lb.get("clean"):
        return None
    kinds = []
    for s in lb.get("signs", []):
        if s["kind"] not in kinds:
            kinds.append(s["kind"])
    why = ("The log shows that " + ", and ".join(SIGN_WORDS[k] for k in kinds) + ".") if kinds else \
        "The log shows no reason: a hang that left no trace, or the machine lost power or was stopped from outside."
    return {"end": lb.get("end"), "start": v.get("boot"), "kinds": kinds, "title": "The server stopped without shutting down", "detail": why}


@router.get("")
def get_status(user: str = Depends(current_user)):
    return status()


class Switch(BaseModel):
    on: bool


@router.post("/{item}")
def set_item(item: str, body: Switch, request: Request, user: str = Depends(current_user)):
    if item not in ("journal", "earlyoom", "restart"):
        raise HTTPException(404, "No such protection")
    try:
        _apply(item, body.on)
    except HTTPException:
        audit(user, request.client.host, "hangguard", target=item, on=body.on, ok=False)
        raise
    audit(user, request.client.host, "hangguard", target=item, on=body.on, ok=True)
    return status(fresh=True)


def _apply(item, turn_on):
    if item != "restart":
        run(item, "on" if turn_on else "off")
        return
    for k, (on, off) in RESTART.items():
        if kernel(k) is None:
            continue                                        # an older kernel without softlockup_panic, say
        if turn_on:
            sysctl.run("set", k, str(on))
        else:
            sysctl.run("set", k, str(off))                  # off now ...
            sysctl.run("forget", k)                         # ... and no longer set at the next boot


def alerts():
    """A boot that ended without shutting down, within the last week (alerts.py)."""
    try:
        v = status()
    except Exception:
        return []
    d = v.get("verdict")
    if not d or not d.get("end") or time.time() - (v.get("boot") or 0) > ALERT_DAYS * 86400:
        return []
    return [{"id": f"hang-{d['end']}", "severity": "warning", "kind": "hang", "title": d["title"],
             "detail": f"Its last boot ended at about {time.strftime('%d %b %H:%M UTC', time.gmtime(d['end']))} without shutting down. "
                       + d["detail"] + " See the Hang guard page.", "link": "/hangguard.html"}]
