"""Client side of the bridge: asks `adminpanel-bridge` on another machine to do one thing.

One short SSH connection per call. The other machine's host key must already be in a root-owned
known-hosts file (REMOTE_KNOWN_HOSTS), the same way the local Terminal pins this machine's key, so
the panel cannot be tricked into talking to an impostor and cannot change the file itself.
"""
import json, os, re, socket, threading, time
from pathlib import Path

import paramiko
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel

from auth import current_user
from audit import audit
from store import PersistentDict

router = APIRouter(prefix="/api/remote")

hosts = PersistentDict("remote_hosts")                   # id -> {name, address, port, user, key}
REMOTE_KNOWN_HOSTS = Path(os.environ.get("ADMINPANEL_STATE", "/var/lib/adminpanel")) / "remote_known_hosts"
# The panel's private key for other machines lives in the root-owned state folder: the panel can
# read it (group adminpanel) but cannot replace it. `adminpanel-setup remote-key` creates it.
KEY_DIR = Path(os.environ.get("ADMINPANEL_STATE", "/var/lib/adminpanel"))
MAX_ANSWER = 1024 * 1024
TIMEOUT = 15
HOST_ID = re.compile(r"^[0-9a-f]{8}$")
NAME_OK = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,39}$")
ADDRESS_OK = re.compile(r"^[A-Za-z0-9._:-]{1,253}$")
MAX_HOSTS = 50
_lock = threading.Lock()


class RemoteError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status, self.message = status, message


def get_host(host_id):
    if not isinstance(host_id, str) or not HOST_ID.match(host_id):
        raise RemoteError(404, "Unknown server")
    rec = hosts.get(host_id)
    if rec is None:
        raise RemoteError(404, "Unknown server")
    return rec


def call(host_id, op, args=None, wait=None):
    """Runs one bridge operation on a listed server and returns its result. `wait`: seconds to wait for the answer
    when the operation takes longer than usual (6.68.0: restarting network time takes up to about 25 seconds)."""
    rec = get_host(host_id)
    if not REMOTE_KNOWN_HOSTS.exists():
        raise RemoteError(502, "No host keys are pinned for remote servers yet")
    client = paramiko.SSHClient()
    client.load_host_keys(str(REMOTE_KNOWN_HOSTS))
    client.set_missing_host_key_policy(paramiko.RejectPolicy())
    try:
        client.connect(rec["address"], port=rec.get("port", 22), username=rec["user"],
                       key_filename=str(KEY_DIR / rec["key"]), look_for_keys=False, allow_agent=False,
                       timeout=TIMEOUT, banner_timeout=TIMEOUT, auth_timeout=TIMEOUT)
        stdin, stdout, _ = client.exec_command("adminpanel-bridge", timeout=wait or TIMEOUT)  # nosec B601: a fixed command; the request goes in as JSON on stdin
        stdin.write(json.dumps({"id": 1, "op": op, "args": args or {}}) + "\n")
        stdin.flush()
        stdin.channel.shutdown_write()
        line = stdout.readline(MAX_ANSWER + 1)
    except paramiko.BadHostKeyException:
        raise RemoteError(502, "The server's host key has changed")
    except paramiko.AuthenticationException:
        raise RemoteError(502, "That server refused the panel's key. Run 'sudo adminpanel-setup remote-enable' there again")
    except paramiko.SSHException as e:
        if "not found in known_hosts" in str(e):
            raise RemoteError(502, "The server's host key is not pinned")
        if "banner" in str(e).lower():
            raise RemoteError(502, "That server accepted the connection but did not answer in time (busy or starting up?). Try again in a minute")
        raise RemoteError(502, "The connection to that server broke during sign-in. Try again in a minute")
    except EOFError:
        raise RemoteError(502, "The connection to that server was closed during sign-in. Try again in a minute")
    except (TimeoutError, socket.timeout):
        raise RemoteError(502, "That server did not answer in time (busy, starting up, or a firewall is dropping the connection)")
    except ConnectionRefusedError:
        raise RemoteError(502, "That server refused the connection: the SSH server is not running there, or the port is wrong")
    except ConnectionResetError:
        raise RemoteError(502, "The connection to that server was reset during sign-in. Try again in a minute")
    except OSError as e:
        if isinstance(e, paramiko.ssh_exception.NoValidConnectionsError):
            raise RemoteError(502, "That server refused the connection: the SSH server is not running there, or the port is wrong")
        raise RemoteError(502, "Could not reach that server (network or firewall)")
    finally:
        client.close()
    if not line or len(line) > MAX_ANSWER:
        raise RemoteError(502, "No usable answer from that server")
    try:
        ans = json.loads(line)
    except ValueError:
        raise RemoteError(502, "No usable answer from that server")
    if not isinstance(ans, dict) or ans.get("id") != 1:
        raise RemoteError(502, "No usable answer from that server")
    if not ans.get("ok"):
        st = ans.get("status")
        raise RemoteError(st if st in (400, 403, 404, 409, 413, 500) else 502,
                          str(ans.get("error", "failed"))[:200])
    return ans.get("result")


# ------------------------------------------------------------------ the list of servers
# These three are used by `adminpanel-setup add-host / remove-host / list-hosts`, which run them as
# the panel's own account so the database keeps the right owner.
def add_host(name, address, port=22, user="adminpanel-remote", key="remote_key"):
    """Adds a server to the list and returns its id. Raises ValueError with a plain message."""
    if not isinstance(name, str) or not NAME_OK.match(name):
        raise ValueError("The name may use letters, digits, dot, dash and underscore (up to 40 characters)")
    if not isinstance(address, str) or not ADDRESS_OK.match(address) or address.startswith(("-", ".")):
        raise ValueError("That is not a valid address")
    if not isinstance(port, int) or isinstance(port, bool) or not 1 <= port <= 65535:
        raise ValueError("The port must be a number from 1 to 65535")
    with _lock:
        items = hosts.items()
        if len(items) >= MAX_HOSTS:
            raise ValueError(f"At most {MAX_HOSTS} servers can be listed")
        for _hid, rec in items:
            if rec["name"].lower() == name.lower():
                raise ValueError("A server with that name is already in the list")
            if rec["address"].lower() == address.lower() and rec.get("port", 22) == port:
                raise ValueError("That address is already in the list")
        hid = os.urandom(4).hex()
        hosts[hid] = {"name": name, "address": address, "port": port, "user": user, "key": key}
    return hid


def host_label(hid):
    """The name of a listed machine, for the audit log (the id alone says little later on)."""
    rec = hosts.get(hid)
    return rec["name"] if rec else None


def find_host(name):
    for hid, rec in hosts.items():
        if rec["name"].lower() == str(name).lower():
            return hid
    return None


def remove_host(name):
    hid = find_host(name)
    if hid is None:
        raise ValueError("No server with that name")
    hosts.pop(hid, None)
    return hid


def list_hosts():
    return sorted(((hid, rec["name"], rec["address"], rec.get("port", 22)) for hid, rec in hosts.items()),
                  key=lambda r: r[1].lower())


@router.get("/hosts")
def api_hosts(user: str = Depends(current_user)):
    """The listed machines, for the Remote services page. Only the id, name and address."""
    return [{"id": hid, "name": name, "address": addr, "port": port}
            for hid, name, addr, port in list_hosts()]


@router.get("/info")
def api_info(host: str, user: str = Depends(current_user)):
    try:
        return call(host, "system.info")
    except RemoteError as e:
        raise HTTPException(e.status, e.message)


@router.get("/logs")
def api_logs(host: str, name: str, request: Request, lines: int = 100, user: str = Depends(current_user)):
    """The last lines of the journal of one allowed service on a listed machine."""
    try:
        text = call(host, "logs.tail", {"name": name, "lines": lines})
    except RemoteError as e:
        raise HTTPException(e.status, e.message)
    if not isinstance(text, str):
        raise HTTPException(502, "No usable answer from that server")
    audit(user, request.client.host, "remote_logs_read", host=host, host_name=host_label(host), service=name, lines=lines)
    return {"text": text}


class PowerBody(BaseModel):
    host: str
    confirm: str = ""


@router.post("/power/{action}")
def api_power(action: str, body: PowerBody, request: Request, user: str = Depends(current_user)):
    """Reboot or shut down a listed machine. The caller must type the machine's name from the list."""
    if action not in ("reboot", "poweroff"):
        raise HTTPException(404, "Unknown action")
    try:
        get_host(body.host)
    except RemoteError as e:
        raise HTTPException(e.status, e.message)
    name = host_label(body.host)
    if body.confirm.strip().lower() != name.lower():
        raise HTTPException(400, f"Type the machine's name ({name}) to confirm")
    ip = request.client.host
    audit(user, ip, "remote_power", host=body.host, host_name=name, action=action)
    try:
        call(body.host, "power.act", {"action": action})
    except RemoteError as e:
        msg = e.message
        if e.status == 404 and "unknown operation" in msg:
            msg = "That machine has an older adminpanel. Update it, then run 'sudo adminpanel-setup remote-enable' there again"
        audit(user, ip, "remote_power_failed", host=body.host, host_name=name, action=action, error=msg[:200])
        raise HTTPException(e.status if e.status != 404 else 409, msg)
    return {"ok": True, "message": name + (" is rebooting now." if action == "reboot" else " is shutting down now.")}


# ------------------------------------------------------------------ updating a listed machine (6.61.0)
# From the Servers page: refresh the package lists there, then install its updates (both as that machine's own update
# job, through the bridge), then read its version again. It runs here in the background, so the page can be closed;
# the page asks GET /api/remote/updates for how it is going. One at a time per machine.
STEPS = (("update", "Refreshing the package lists"), ("upgrade", "Installing the updates"))
POLL = 5                        # seconds between looks at the job
STEP_LIMIT = 60 * 60            # the longest one step may take
LOST_LIMIT = 24                 # looks in a row without an answer (2 minutes) before giving up
_jobs = {}                      # host id -> state
_jobs_lock = threading.Lock()


def _set(hid, **kw):
    with _jobs_lock:
        _jobs[hid] = {**_jobs.get(hid, {}), **kw, "changed": int(time.time())}


def _wait(hid, before):
    """Follows the job that was just started on that machine until it ends. Returns its last state."""
    lost, started = 0, time.time()
    while time.time() - started < STEP_LIMIT:
        time.sleep(POLL)
        try:
            job = call(hid, "updates.job")
            lost = 0
        except RemoteError as e:
            lost += 1
            if lost >= LOST_LIMIT:
                raise RemoteError(502, f"Lost contact with that machine for two minutes ({e.message}). Its update may still be running; look at its own Software updates page.")
            continue
        if not isinstance(job, dict):
            continue
        _set(hid, tail=[str(x)[:300] for x in (job.get("tail") or [])][-15:])
        if job.get("id") != before and not job.get("running") and job.get("rc") is not None:
            return job
    raise RemoteError(504, "The update took more than an hour. Look at that machine's own Software updates page.")


def _tell(etype, severity, title, detail):
    """6.62.2: the result as an alert, so phones learn it without watching the page."""
    try:
        import mobileevents
        mobileevents.emit(etype, severity, title, detail, "host", None, None, None)
    except Exception:
        pass


def _run_updates(hid, name, user, ip):
    try:
        for kind, words in STEPS:
            _set(hid, step=kind, words=words, tail=[])
            before = (call(hid, "updates.job") or {}).get("id")
            call(hid, "updates.start", {"kind": kind})
            job = _wait(hid, before)
            if job.get("rc") != 0:
                raise RemoteError(500, f"{words} failed there (exit status {job.get('rc')}). The last lines it printed are below.")
        version = ""
        try:
            version = str((call(hid, "ping") or {}).get("version", ""))[:40]
        except RemoteError:
            pass
        _set(hid, state="done", step="", words="Done", version=version, finished=int(time.time()))
        audit(user, ip, "remote_updates_done", host=hid, host_name=name, version=version)
        _tell("fleet_update_done", "ok", f"{name} updated" + (f" to AdminPanel {version}" if version else ""),
              "Its package lists were refreshed and its updates installed " + ("(on schedule)." if user == "schedule" else f"(started by {user} on the Servers page)."))
    except RemoteError as e:
        msg = e.message
        if e.status == 404 and "unknown operation" in msg:
            msg = "That machine has an older AdminPanel (before 6.61.0). Update it once on its own panel, then run 'sudo adminpanel-setup remote-updates on' there."
        _set(hid, state="failed", error=msg[:300], finished=int(time.time()))
        audit(user, ip, "remote_updates_failed", host=hid, host_name=name, error=msg[:200])
        _tell("fleet_update_failed", "warning", f"Updating {name} failed", msg[:300])
    except Exception:
        _set(hid, state="failed", error="Something went wrong here while following the update.", finished=int(time.time()))
        _tell("fleet_update_failed", "warning", f"Updating {name} failed", "Something went wrong here while following the update.")


class UpdatesBody(BaseModel):
    host: str
    confirm: str = ""


@router.post("/updates")
def api_updates(body: UpdatesBody, request: Request, user: str = Depends(current_user)):
    """Update a listed machine: its package lists, then all its updates (AdminPanel too). Type its name to confirm."""
    try:
        get_host(body.host)
    except RemoteError as e:
        raise HTTPException(e.status, e.message)
    name = host_label(body.host)
    if body.confirm.strip().lower() != name.lower():
        raise HTTPException(400, f"Type the machine's name ({name}) to confirm")
    with _jobs_lock:
        cur = _jobs.get(body.host)
        if cur and cur.get("state") == "running":
            raise HTTPException(409, f"{name} is being updated already.")
        _jobs[body.host] = {"state": "running", "step": "", "words": "Starting", "tail": [], "started": int(time.time()),
                            "by": user, "changed": int(time.time())}
    ip = request.client.host
    audit(user, ip, "remote_updates_started", host=body.host, host_name=name)
    threading.Thread(target=_run_updates, args=(body.host, name, user, ip), name=f"remote-updates-{body.host}", daemon=True).start()
    return {"ok": True, "message": f"Updating {name}. This page shows how it is going; you can close it."}


@router.get("/updates")
def api_updates_state(host: str, user: str = Depends(current_user)):
    try:
        get_host(host)
    except RemoteError as e:
        raise HTTPException(e.status, e.message)
    with _jobs_lock:
        return dict(_jobs.get(host) or {"state": "none"})


# ---- 6.68.0: the clock of a listed machine. Looking at it, and restarting its network time (its Date & time page's
# button) when that machine allows it (`sudo adminpanel-setup remote-clock on` there). Setting its clock from its
# hardware clock is never done from here: that needs someone at that machine.
OLD_BRIDGE = "That machine has an older adminpanel (before 6.68.0). Update it first."


@router.get("/clock")
def api_clock(host: str, user: str = Depends(current_user)):
    try:
        get_host(host)
        return call(host, "clock.info")
    except RemoteError as e:
        if e.status == 404 and "unknown operation" in e.message:
            raise HTTPException(409, OLD_BRIDGE)
        raise HTTPException(e.status, e.message)


class ClockBody(BaseModel):
    host: str


@router.post("/clock/resync")
def api_clock_resync(body: ClockBody, request: Request, user: str = Depends(current_user)):
    try:
        get_host(body.host)
    except RemoteError as e:
        raise HTTPException(e.status, e.message)
    name, ip = host_label(body.host), request.client.host
    try:
        res = call(body.host, "clock.resync", None, wait=60)
    except RemoteError as e:
        msg = OLD_BRIDGE if e.status == 404 and "unknown operation" in e.message else e.message
        audit(user, ip, "remote_clock_resync", host=body.host, host_name=name, ok=False, error=msg[:200])
        raise HTTPException(409 if e.status == 404 else e.status, msg)
    audit(user, ip, "remote_clock_resync", host=body.host, host_name=name, ok=True)
    try:
        import fleet
        fleet.forget_remote(body.host)
    except Exception:
        pass
    good = isinstance(res, dict) and res.get("synced")
    return {"ok": True, "clock": res,
            "message": f"{name}: network time restarted" + (" and the clock is synchronized." if good else "; it may take a few minutes to synchronize.")}


# ---- 6.62.1: update all behind, one machine after another; stops at the first that fails
_batch = {"state": "none"}


class AllBody(BaseModel):
    hosts: list[str]
    confirm: str = ""


def _run_batch(ids, names, user, ip):
    note = ""
    for i, hid in enumerate(ids):
        with _jobs_lock:
            if _batch.get("stop"):
                note = f"Stopped after {i} of {len(ids)}."
                break
            _batch.update(at=i, changed=int(time.time()))
            _jobs[hid] = {"state": "running", "step": "", "words": "Starting", "tail": [], "started": int(time.time()),
                          "by": user, "changed": int(time.time())}
        audit(user, ip, "remote_updates_started", host=hid, host_name=names[i], batch=True)
        _run_updates(hid, names[i], user, ip)
        with _jobs_lock:
            st = dict(_jobs.get(hid) or {})
        if st.get("state") != "done":
            note = f"{names[i]}: {st.get('error') or 'the update failed.'} Stopped there; the others were not started."
            break
    else:
        note = f"All {len(ids)} updated."
    with _jobs_lock:
        _batch.update(state="finished", note=note, finished=int(time.time()), changed=int(time.time()))
    audit(user, ip, "remote_updates_all_finished", count=len(ids), note=note[:200])


@router.post("/updates/all")
def api_updates_all(body: AllBody, request: Request, user: str = Depends(current_user)):
    """Update several listed machines one after another (6.62.1). Type "update all" to confirm."""
    if body.confirm.strip().lower() != "update all":
        raise HTTPException(400, "Type update all to confirm")
    ids = []
    for hid in body.hosts[:50]:
        if hid not in ids:
            try:
                get_host(hid)
            except RemoteError as e:
                raise HTTPException(e.status, e.message)
            ids.append(hid)
    if not ids:
        raise HTTPException(400, "No machines given")
    _start_batch(ids, user, request.client.host)
    return {"ok": True, "message": f"Updating {len(ids)} machines, one after another. You can close this page."}


def _start_batch(ids, user, ip, scheduled=False):
    with _jobs_lock:
        if _batch.get("state") == "running":
            raise HTTPException(409, "An update of several machines is running already.")
        busy = [hid for hid in ids if (_jobs.get(hid) or {}).get("state") == "running"]
        if busy:
            raise HTTPException(409, f"{host_label(busy[0])} is being updated already.")
        names = [host_label(h) for h in ids]
        _batch.clear()
        _batch.update(state="running", ids=ids, names=names, at=0, stop=False, note="", by=user, scheduled=scheduled,
                      started=int(time.time()), changed=int(time.time()))
    audit(user, ip, "remote_updates_all_started", count=len(ids), hosts=",".join(names)[:200], scheduled=scheduled)
    threading.Thread(target=_run_batch, args=(ids, names, user, ip), name="remote-updates-all", daemon=True).start()
    return names


@router.post("/updates/all/stop")
def api_updates_all_stop(request: Request, user: str = Depends(current_user)):
    with _jobs_lock:
        if _batch.get("state") != "running":
            raise HTTPException(409, "No update of several machines is running.")
        _batch["stop"] = True
    audit(user, request.client.host, "remote_updates_all_stop")
    return {"ok": True, "message": "It stops after the machine being updated now."}


@router.get("/updates/all")
def api_updates_all_state(user: str = Depends(current_user)):
    with _jobs_lock:
        return dict(_batch)


# ---- 6.63.0: update all behind on a schedule
# A day (every day, or one weekday) and a time, in this server's local time. At that time, the servers on the Servers
# page that are behind, on the remote list, and allowed (remote-updates on, asked with `sudo -l` there, which runs
# nothing) are updated one after another, as with Update all behind; it stops at the first that fails. A server that
# does not answer, or is not allowed, is left out and named. If the panel is down at that minute, it still runs within
# the next 30 minutes; after that the slot is missed and the next one counts.
schedule = PersistentDict("fleet_update_schedule")
DAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
DAY_NAMES = {"daily": "Every day", "mon": "Monday", "tue": "Tuesday", "wed": "Wednesday", "thu": "Thursday", "fri": "Friday",
             "sat": "Saturday", "sun": "Sunday"}
TIME_RE = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")
WINDOW = 1800


def _sched():
    s = schedule.get("cfg") or {}
    day = s.get("day") if s.get("day") in DAY_NAMES else "sun"
    t = s.get("time") if isinstance(s.get("time"), str) and TIME_RE.match(s.get("time")) else "03:00"
    return {"enabled": s.get("enabled") is True, "day": day, "time": t}


def _slot_start(cfg, lt):
    """The start of today's slot as epoch seconds, or None when there is none today."""
    if cfg["day"] != "daily" and DAYS[lt.tm_wday] != cfg["day"]:
        return None
    hh, mm = (int(x) for x in cfg["time"].split(":"))
    return time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday, hh, mm, 0, 0, 0, -1))


def due(now=None):
    """The key of the slot that should run now ("2026-11-30 03:00"), or None."""
    cfg = _sched()
    if not cfg["enabled"]:
        return None
    now = time.time() if now is None else now
    lt = time.localtime(now)
    start = _slot_start(cfg, lt)
    if start is None or not (start <= now < start + WINDOW):
        return None
    key = time.strftime("%Y-%m-%d ", lt) + cfg["time"]
    return None if schedule.get("slot") == key else key


def next_run(now=None):
    cfg = _sched()
    if not cfg["enabled"]:
        return None
    now = time.time() if now is None else now
    for d in range(0, 8):
        lt = time.localtime(now + d * 86400)
        start = _slot_start(cfg, lt)
        if start is not None and start > now:
            return int(start)
    return None


def run_scheduled(key):
    """Runs one slot: picks the servers, checks each is allowed, starts the batch. Records what happened."""
    schedule["slot"] = key
    import fleet
    picked, skipped = [], []
    try:
        rows = fleet.list_hosts("schedule")
    except Exception:
        rows = {"hosts": []}
    for h in rows.get("hosts", []):
        if not (h.get("behind") and h.get("remote")):
            continue
        try:
            job = call(h["remote"], "updates.job")
        except RemoteError as e:
            skipped.append(f"{h['name']} (did not answer: {e.message[:80]})")
            continue
        if not isinstance(job, dict) or "allowed" not in job:
            skipped.append(f"{h['name']} (its AdminPanel is older than 6.63.0; update it once by hand)")
            continue
        if job.get("allowed") is not True:
            skipped.append(f"{h['name']} (not allowed there: sudo adminpanel-setup remote-updates on)")
            continue
        if job.get("running"):
            skipped.append(f"{h['name']} (an update job is running there)")
            continue
        picked.append(h["remote"])
    note = ""
    if picked:
        try:
            names = _start_batch(picked, "schedule", "-", scheduled=True)
            note = f"Started: {', '.join(names)}."
        except HTTPException as e:
            note = f"Not started: {e.detail}"
            picked = []
    else:
        note = "Nothing to update: no server here is behind and allowed."
    if skipped:
        note += " Left out: " + "; ".join(skipped) + "."
    schedule["last"] = {"slot": key, "at": int(time.time()), "note": note[:600], "count": len(picked)}
    audit("schedule", "-", "remote_updates_scheduled", slot=key, count=len(picked), note=note[:200])
    if skipped and not picked:
        _tell("fleet_update_skipped", "warning", "Scheduled update: nothing was updated", note[:400])


def _schedule_worker():
    while True:
        try:
            key = due()
            if key:
                run_scheduled(key)
        except Exception:
            pass
        time.sleep(30)


def start_schedule():
    threading.Thread(target=_schedule_worker, name="remote-update-schedule", daemon=True).start()


class ScheduleBody(BaseModel):
    enabled: bool
    day: str
    time: str


def _schedule_view():
    cfg = _sched()
    nxt = next_run()
    return {**cfg, "next": nxt, "next_text": time.strftime("%a %d %b %H:%M", time.localtime(nxt)) if nxt else "",
            "last": schedule.get("last") or None, "days": DAY_NAMES, "tz": time.strftime("%Z")}


@router.get("/updates/schedule")
def api_schedule(user: str = Depends(current_user)):
    return _schedule_view()


@router.put("/updates/schedule")
def api_schedule_set(body: ScheduleBody, request: Request, user: str = Depends(current_user)):
    if body.day not in DAY_NAMES:
        raise HTTPException(400, "Pick every day or a day of the week")
    if not TIME_RE.match(body.time.strip()):
        raise HTTPException(400, "Give the time as HH:MM, 24-hour, for example 03:00")
    schedule["cfg"] = {"enabled": bool(body.enabled), "day": body.day, "time": body.time.strip()}
    if body.enabled:
        # a slot that is already open right now (set at 03:10 for 03:00) does not run at once; the next one counts
        lt = time.localtime()
        start = _slot_start(_sched(), lt)
        if start is not None and start <= time.time() < start + WINDOW:
            schedule["slot"] = time.strftime("%Y-%m-%d ", lt) + _sched()["time"]
    audit(user, request.client.host, "remote_updates_schedule", enabled=bool(body.enabled), day=body.day, time=body.time.strip())
    return _schedule_view()
