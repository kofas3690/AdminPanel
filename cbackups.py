"""Container and stack backups (6.92.0): /api/containers/backups.

The backup helper (adminpanel-backup cbackup, clist, cdelete, crestore) saves a container's (or a stack's) folders and
named volumes into the same backup place as the server backup (local, a backup share or a disk), and puts them back
where they were, moving what is there now aside instead of deleting it. A backup and a restore run as jobs (minutes,
for big data), followed at /api/containers/jobs/ID like a download. For administrators (roles.ADMIN_ONLY), as the
backups and the containers' settings are. Every run is in the audit log.

Scheduled backups (6.94.0): an administrator ticks containers and stacks on the Backups page and chooses the days, a time,
whether they are stopped while copied, and how many backups of each are kept. At that time each one is backed up in turn
by the same helper command. One that fails is an alert (Alerts page, email or chat, the phone: container_backup_failed)
until its next backup works; another backup or restore that is running is waited for. The last 50 results are kept."""
import json, re, subprocess, threading, time
from typing import List, Literal
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from auth import current_user
from audit import audit
from store import PersistentDict
import containers

router = APIRouter(prefix="/api/containers/backups")
SUDO = "/usr/bin/sudo"
HELPER = "/usr/local/sbin/adminpanel-backup"
ENV = {"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LC_ALL": "C"}
FILE = r"^adminpanel-ctr--(container|stack)--[A-Za-z0-9][A-Za-z0-9_.-]{0,63}--\d{8}-\d{6}\.tar\.gz$"
CNAME = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9_.-]{0,62}$")
SNAME = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")


def _run(*args, timeout=120):
    try:
        r = subprocess.run([SUDO, "-n", HELPER, *args], capture_output=True, text=True, errors="replace", timeout=timeout, env=ENV,
                           stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        raise HTTPException(504, "The backup helper took too long")
    if r.returncode != 0:
        raise HTTPException(400, ((r.stderr or r.stdout).strip() or "The backup helper failed")[:300])
    return r


@router.get("")
def listing(kind: str = Query("", pattern="^(container|stack)?$"), name: str = Query("", max_length=64), user: str = Depends(current_user)):
    try:
        d = json.loads(_run("clist", timeout=120).stdout)
    except ValueError:
        raise HTTPException(500, "The backup helper returned something unexpected")
    if kind:
        d["backups"] = [b for b in d.get("backups", []) if b["kind"] == kind and (not name or b["name"] == name)]
    return d


def _keep():
    return str(schedule_settings()["keep"])


def _worker(j, args, ip, event, target):
    result = None
    try:
        p = subprocess.Popen([SUDO, "-n", HELPER, *args], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace",
                             env=ENV, stdin=subprocess.DEVNULL)
        for line in p.stdout:
            line = line.rstrip("\n")
            if line.startswith("RESULT "):
                try:
                    result = json.loads(line[7:])
                except ValueError:
                    pass
                continue
            containers._feed(j, line)
        ok = p.wait(timeout=60) == 0
    except Exception as e:
        ok = False
        containers._feed(j, str(e)[:300])
    err = "" if ok else (j["lines"][-1] if j["lines"] else "The backup helper failed")
    containers._finish(j, ok, err, result)
    audit(j["by"], ip, event, target=target[:120], ok=ok, **({} if ok else {"error": err[:200]}))


class BackupAsk(BaseModel):
    kind: Literal["container", "stack"]
    name: str = Field(min_length=1, max_length=64)
    stop: bool = True


@router.post("/run")
def run_backup(body: BackupAsk, request: Request, user: str = Depends(current_user)):
    if not (CNAME if body.kind == "container" else SNAME).match(body.name):
        raise HTTPException(400, "Not a container or stack name")
    j = containers._new_job("backup", f"Back up {body.kind} {body.name}", user)
    threading.Thread(target=_worker, args=(j, ("cbackup", body.kind, body.name, "1" if body.stop else "0", user, _keep()), request.client.host,
                                           "container_backup", f"{body.kind} {body.name}"), daemon=True).start()
    return {"job": j["id"]}


class FileAsk(BaseModel):
    file: str = Field(pattern=FILE)


@router.post("/restore")
def restore(body: FileAsk, request: Request, user: str = Depends(current_user)):
    j = containers._new_job("backup", "Put back " + body.file, user)
    threading.Thread(target=_worker, args=(j, ("crestore", body.file, user), request.client.host, "container_restore", body.file), daemon=True).start()
    return {"job": j["id"]}


@router.post("/delete")
def delete(body: FileAsk, request: Request, user: str = Depends(current_user)):
    try:
        _run("cdelete", body.file, timeout=120)
    except HTTPException as e:
        audit(user, request.client.host, "container_backup_delete", target=body.file, ok=False, error=str(e.detail)[:200])
        raise
    audit(user, request.client.host, "container_backup_delete", target=body.file, ok=True)
    return {"ok": True}


# ---- scheduled backups (6.94.0)
sched = PersistentDict("container_backup_schedule")
DEFAULTS = {"enabled": False, "time": "02:30", "days": [0, 1, 2, 3, 4, 5, 6], "stop": True, "keep": 10, "containers": [], "stacks": []}
HISTORY = 50
BUSY_TRIES, BUSY_WAIT = 30, 60          # another backup or restore holds the lock: wait up to half an hour for it
_slock = threading.Lock()
_srun = {"on": False}


def schedule_settings():
    s = dict(DEFAULTS)
    s.update(sched.get("cfg") or {})
    return s


def schedule_state():
    return {"last_day": "", "history": [], "failed": {}, **(sched.get("state") or {})}


def _today(now=None):
    return time.strftime("%Y-%m-%d", time.localtime(now or time.time()))


def due(now=None, cfg=None, st=None):
    """True when a scheduled run is due: switched on, something chosen, today is one of its days, past its time, not run yet today."""
    cfg, st = cfg or schedule_settings(), st or schedule_state()
    if not cfg["enabled"] or not (cfg["containers"] or cfg["stacks"]):
        return False
    lt = time.localtime(now or time.time())
    return lt.tm_wday in cfg["days"] and time.strftime("%H:%M", lt) >= cfg["time"] and st["last_day"] != _today(now)


def _backup_one(kind, name, cfg, who):
    """(ok, result or None, why) for one backup, waiting while another backup or restore is running (exit code 3)."""
    for _ in range(BUSY_TRIES):
        lines, result, code = [], None, 1
        try:
            p = subprocess.Popen([SUDO, "-n", HELPER, "cbackup", kind, name, "1" if cfg["stop"] else "0", who, str(cfg["keep"])],
                                 stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace", env=ENV, stdin=subprocess.DEVNULL)
            for line in p.stdout:
                line = line.rstrip("\n")
                if line.startswith("RESULT "):
                    try:
                        result = json.loads(line[7:])
                    except ValueError:
                        pass
                elif line:
                    lines.append(line[:300])
            code = p.wait(timeout=60)
        except Exception as e:
            lines.append(str(e)[:300])
        if code != 3:
            return code == 0, result, ("" if code == 0 else (lines[-1] if lines else "The backup helper failed"))
        time.sleep(BUSY_WAIT)
    return False, None, "Another container backup or restore was running the whole time."


def run_schedule(who="system", ip="-"):
    """One scheduled run: each chosen container, then each chosen stack. Returns the results, or None when one is running already."""
    with _slock:
        if _srun["on"]:
            return None
        _srun["on"] = True
    try:
        cfg, st = schedule_settings(), schedule_state()
        st["last_day"] = _today()
        sched["state"] = st
        done = []
        for kind, name in [("container", n) for n in cfg["containers"]] + [("stack", n) for n in cfg["stacks"]]:
            ok, res, why = _backup_one(kind, name, cfg, who)
            r = {"t": int(time.time()), "kind": kind, "name": name, "ok": ok, "why": why[:300],
                 "file": (res or {}).get("file", ""), "size": (res or {}).get("size", 0)}
            done.append(r)
            st = schedule_state()
            key = ("c:" if kind == "container" else "s:") + name
            if ok:
                st["failed"].pop(key, None)
            else:
                st["failed"][key] = {"t": r["t"], "why": why[:300]}
            st["history"] = ([r] + st["history"])[:HISTORY]
            sched["state"] = st
            audit(who, ip, "container_backup", target=f"{kind} {name}"[:120], ok=ok, scheduled=True, **({} if ok else {"error": why[:200]}))
        return done
    finally:
        _srun["on"] = False


def alerts():
    """For alerts.py: each chosen container or stack whose last scheduled backup failed."""
    cfg, out = schedule_settings(), []
    for key, f in sorted(schedule_state()["failed"].items()):
        kind, name = ("container" if key.startswith("c:") else "stack"), key[2:]
        if name not in cfg["containers" if kind == "container" else "stacks"]:
            continue
        out.append({"id": "cbackup:" + key, "severity": "warning", "kind": "container-backup", "container": name,
                    "title": f"The scheduled backup of {name} failed",
                    "detail": f"{f.get('why') or 'The backup helper failed'}. It is tried again at the next scheduled time; Back up now on its "
                              + ("page" if kind == "container" else "stack's Backups") + " tries at once.",
                    "link": "/backups.html"})
    return out


def watcher():
    time.sleep(150)
    while True:
        try:
            if due():
                run_schedule()
        except Exception as e:                       # keep the loop alive whatever happens
            audit("system", "-", "container_backup_schedule_failed", error=str(e)[:300])
        time.sleep(300)


def start_watcher():
    threading.Thread(target=watcher, name="container-backups", daemon=True).start()


@router.get("/schedule")
def get_schedule(user: str = Depends(current_user)):
    st = schedule_state()
    return {"settings": schedule_settings(), "history": st["history"], "failed": st["failed"], "last_day": st["last_day"], "running": _srun["on"]}


class Schedule(BaseModel):
    enabled: bool
    time: str = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    days: List[int] = Field(min_length=1, max_length=7)
    stop: bool = True
    keep: int = Field(10, ge=1, le=60)
    containers: List[str] = Field(default_factory=list, max_length=200)
    stacks: List[str] = Field(default_factory=list, max_length=200)


@router.put("/schedule")
def save_schedule(body: Schedule, request: Request, user: str = Depends(current_user)):
    if any(d < 0 or d > 6 for d in body.days):
        raise HTTPException(400, "Days are 0 (Monday) to 6 (Sunday)")
    if any(not CNAME.match(n) for n in body.containers) or any(not SNAME.match(n) for n in body.stacks):
        raise HTTPException(400, "Not a container or stack name")
    cfg = {**body.model_dump(), "days": sorted(set(body.days)), "containers": sorted(set(body.containers)), "stacks": sorted(set(body.stacks))}
    before = schedule_settings()
    sched["cfg"] = cfg
    st = schedule_state()
    st["failed"] = {k: v for k, v in st["failed"].items() if k[2:] in cfg["containers" if k[0] == "c" else "stacks"]}
    if cfg["enabled"] and (not before["enabled"] or cfg["time"] != before["time"]) and time.strftime("%H:%M") >= cfg["time"]:
        st["last_day"] = _today()                    # switched on (or moved) after today's time: the first run is the next chosen day
    sched["state"] = st
    audit(user, request.client.host, "container_backup_schedule", enabled=cfg["enabled"], time=cfg["time"], days=cfg["days"], keep=cfg["keep"],
          stop=cfg["stop"], containers=len(cfg["containers"]), stacks=len(cfg["stacks"]))
    return cfg


@router.post("/schedule/run")
def run_schedule_now(request: Request, user: str = Depends(current_user)):
    if _srun["on"]:
        raise HTTPException(409, "The scheduled backups are running already.")
    cfg = schedule_settings()
    if not (cfg["containers"] or cfg["stacks"]):
        raise HTTPException(400, "Choose at least one container or stack first.")
    threading.Thread(target=run_schedule, args=(user, request.client.host), daemon=True).start()
    return {"started": True}
