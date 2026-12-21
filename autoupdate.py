"""Automatic updates for containers and stacks (6.88.0).

An administrator chooses which containers (not part of a Compose project) and which stacks are updated automatically,
and when (once a day, at a time of this server's clock). At that time the panel checks every image's registry (as
"Check now" does, imageupdates.py), and for each chosen one with a newer image:
  * a container: the Docker helper's `autoupdate ID BY SECONDS`: the newest image with the same settings, then the
    new container is watched; if it stops, restarts or turns unhealthy, the old container is put back as it was;
  * a stack: the stacks helper's `autoupdate NAME SECONDS`: pull and up -d, then its containers are watched; if one
    breaks, the previous images come back.
Only running containers and stacks are updated, and (7.9.26) containers on a schedule while they wait for their next
run: they are made again without being started (a Podman one only gets the new image), and are not watched, as there
is nothing running to watch; one in the middle of its run is skipped that day. An update that was rolled back is "held": it is not tried again until
the registry has yet another version (or an administrator presses Try again), and it is an alert (Alerts page, email
or chat, the phone: container_update_rolled_back) while it is held. An update that worked is a phone event
(container_auto_updated). Every run is in the audit log, and the last 50 results are kept for the page.

7.9.33: Update all (on the phone): the same run, now, for every container and stack with a newer image in the last check,
not only the chosen ones, with the same watching and rolling back. It shares the lock with the daily run, so the two
never overlap, and it does not count as the day's run. Its progress (which one now, each result) is kept in memory for
the phone to follow; the last one stays until the next."""
import contextlib, json, subprocess, threading, time
from typing import List
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from auth import current_user
from audit import audit
from store import PersistentDict

router = APIRouter(prefix="/api/containers/autoupdate")
store = PersistentDict("auto_update")
SUDO = "/usr/bin/sudo"
DOCKER = "/usr/local/sbin/adminpanel-docker"
STACKS = "/usr/local/sbin/adminpanel-stacks"
ENV = {"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LC_ALL": "C"}
DEFAULTS = {"enabled": False, "time": "04:00", "wait": 90, "containers": [], "stacks": []}
NAME = r"^[a-zA-Z0-9][a-zA-Z0-9_.-]{0,62}$"
STACK = r"^[a-z0-9][a-z0-9_-]{0,63}$"
KEEP = 50
_lock = threading.Lock()
_run = {"on": False}
_progress = {}                                       # 7.9.33: the last run's progress, for the phone to follow


def settings():
    s = dict(DEFAULTS)
    s.update(store.get("cfg") or {})
    return s


def state():
    return {"last_day": "", "history": [], "held": {}, **(store.get("state") or {})}


def _save_state(st):
    store["state"] = st


def _today(now=None):
    return time.strftime("%Y-%m-%d", time.localtime(now or time.time()))


def due(now=None, cfg=None, st=None):
    """True when today's run is due: switched on, past the time, and not run yet today."""
    cfg, st = cfg or settings(), st or state()
    if not cfg["enabled"] or not (cfg["containers"] or cfg["stacks"]):
        return False
    return time.strftime("%H:%M", time.localtime(now or time.time())) >= cfg["time"] and st["last_day"] != _today(now)


def _helper(cmd, *args, timeout=1800):
    """(exit code, lines) of a helper, its RESULT line left out."""
    lines = []
    try:
        p = subprocess.Popen([SUDO, "-n", cmd, *args], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace", env=ENV,
                             stdin=subprocess.DEVNULL)
        for line in p.stdout:
            line = line.rstrip("\n")
            if not line.startswith("RESULT "):
                lines.append(line[:300])
        return p.wait(timeout=timeout), lines[-200:]
    except Exception as e:
        return 1, lines + [str(e)[:300]]


def plan(cfg, results, listing, st):
    """What today's run would update: [(kind, name, container id or "", remotes)], and what it skips with why."""
    todo, skipped = [], []
    by_name = {c.get("name"): c for c in listing}
    res = results.get("containers") or {}
    for n in cfg["containers"]:
        c, r = by_name.get(n), res.get(n) or {}
        if not c:
            skipped.append((n, "it is gone"))
        elif c.get("project"):
            skipped.append((n, "it belongs to a Compose project; choose its stack instead"))
        elif (c.get("schedule") or {}).get("running") or (c.get("schedule") and c.get("state") == "running"):
            skipped.append((n, "it was doing its scheduled run; it is updated after the run"))       # 7.9.26
        elif c.get("state") != "running" and not c.get("schedule"):
            skipped.append((n, "it is not running"))      # 7.9.26: one on a schedule waits for its timer, and is updated
        elif r.get("status") not in ("update", "downloaded"):
            continue
        elif st["held"].get("c:" + n, {}).get("remote") == [r.get("remote", "")]:
            skipped.append((n, "held: its last automatic update was rolled back"))
        else:
            todo.append(("container", n, c["id"], [r.get("remote", "")]))
    for s in cfg["stacks"]:
        mine = [(k, v) for k, v in res.items() if v.get("project") == s]
        if not mine:
            skipped.append((s, "no container of it is known"))
            continue
        ups = sorted(v.get("remote", "") for k, v in mine if v.get("status") in ("update", "downloaded"))
        if not ups:
            continue
        if st["held"].get("s:" + s, {}).get("remote") == ups:
            skipped.append((s, "held: its last automatic update was rolled back"))
        else:
            todo.append(("stack", s, "", ups))
    return todo, skipped


def everything(results, listing):
    """7.9.33: Update all: every container (not of a Compose project) and every stack with a newer image."""
    res = results.get("containers") or {}
    ups = {n: r for n, r in res.items() if r.get("status") in ("update", "downloaded")}
    names = {c.get("name") for c in listing}
    return {"containers": sorted(n for n, r in ups.items() if not r.get("project") and n in names),
            "stacks": sorted({r["project"] for r in ups.values() if r.get("project")})}


def progress():
    """7.9.33: {on, all, by, started, ended, total, current, done: [...], skipped: [{name, why}]}, or {} before any run."""
    with _lock:
        return json.loads(json.dumps(_progress)) if _progress else {}


def run_once(who="system", ip="-", all_now=False):
    """One run: check the registries, then update each chosen container and stack that has a newer image. Returns the
    results (or None when a run is going on already). all_now (7.9.33, Update all): every one with a newer image in the
    last check (checked again only when there is none to trust), and not counted as the day's run."""
    with _lock:
        if _run["on"]:
            return None
        _run["on"] = True
        _progress.clear()
        _progress.update(on=True, all=all_now, by=who, started=int(time.time()), ended=0, total=0, current="", done=[], skipped=[])
    try:
        cfg, st = settings(), state()
        import imageupdates, containers
        if not all_now:
            st["last_day"] = _today()
            _save_state(st)
        if not all_now or not imageupdates.results():
            with _lock:
                _progress["current"] = "checking the registries"
            imageupdates.run_check(who)
        listing = json.loads(containers.run("list", timeout=60).stdout).get("containers", [])
        if all_now:
            cfg = {**cfg, **everything(imageupdates.results(), listing)}
        todo, skipped = plan(cfg, imageupdates.results(), listing, st)
        with _lock:
            _progress.update(total=len(todo), current="", skipped=[{"name": n, "why": w} for n, w in skipped])
        done = []
        import updatemaint                     # 7.9.58: a maintenance window while they are recreated (when switched on)
        minutes = min(240, 10 + len(todo) * (int(cfg["wait"]) + 180) // 60)
        with (updatemaint.Holding("manual" if all_now else "containers", minutes) if todo else contextlib.nullcontext()):
            _update_each(todo, cfg, who, ip, all_now, st, done)
        for name, why in skipped:
            done.append({"t": int(time.time()), "kind": "skip", "name": name, "ok": True, "rolled_back": False, "why": why})
        st = {**state(), "held": st["held"]}           # the history and holds of this run, on today's state as it is now
        st["history"] = (done + st["history"])[:KEEP]
        _save_state(st)
        return done
    finally:
        with _lock:
            _run["on"] = False
            _progress.update(on=False, current="", ended=int(time.time()))


def _update_each(todo, cfg, who, ip, all_now, st, done):
    """Each container and stack of one run, in turn (7.9.58: its own function, so the run can hold a maintenance window
    around it)."""
    import imageupdates
    for kind, name, cid, remotes in todo:
        with _lock:
            _progress["current"] = f"{kind} {name}"
        if kind == "container":
            code, lines = _helper(DOCKER, "autoupdate", cid, who, str(cfg["wait"]))
        else:
            code, lines = _helper(STACKS, "autoupdate", name, str(cfg["wait"]))
        rolled = code == 4
        why = next((l[13:] for l in lines if l.startswith("ROLLED BACK: ")), "") if rolled else (lines[-1] if lines and code else "")
        r = {"t": int(time.time()), "kind": kind, "name": name, "ok": code == 0, "rolled_back": rolled, "why": why[:300]}
        done.append(r)
        key = ("c:" if kind == "container" else "s:") + name
        if rolled:
            st["held"][key] = {"remote": remotes, "t": r["t"], "why": why[:300]}
        elif code == 0:
            st["held"].pop(key, None)
            try:
                imageupdates.forget([name]) if kind == "container" else imageupdates.forget(project=name)
            except Exception:
                pass
        audit(who, ip, "container_update_all" if all_now else "container_auto_update", target=f"{kind} {name}"[:100], ok=code == 0,
              **({"rolled_back": True} if rolled else {}), **({"error": why[:200]} if code else {}))
        _event(r, all_now)
        with _lock:
            _progress["done"].append(r)


def _event(r, all_now=False):
    """A phone event for an update that worked (a rolled-back one is an alert while it is held)."""
    if not r["ok"]:
        return
    try:
        import mobileevents
        mobileevents.emit("container_auto_updated", "info", f"{r['name']} was updated" + ("" if all_now else " automatically"),
                          "The newest image runs, and it stayed up while it was watched.", "container", r["name"], "containers")
    except Exception:
        pass


def alerts():
    """For alerts.py: each update that was rolled back and is held."""
    out = []
    for key, h in sorted(state()["held"].items()):
        kind, name = ("container" if key.startswith("c:") else "stack"), key[2:]
        out.append({"id": "auto-update:" + key, "severity": "warning", "kind": "auto-update", "container": name,
                    "title": f"The automatic update of {name} was rolled back",
                    "detail": f"{h.get('why') or 'It did not stay up'}. The {kind} runs as before; it is tried again when there is yet another version, "
                              "or press Try again on the Containers page.",
                    "link": "/containers.html" if kind == "container" else "/compose.html"})
    return out


def watcher():
    time.sleep(120)
    while True:
        try:
            if due():
                run_once()
        except Exception as e:                       # keep the loop alive whatever happens
            audit("system", "-", "container_auto_update_failed", error=str(e)[:300])
        time.sleep(300)


def start_watcher():
    threading.Thread(target=watcher, name="auto-update", daemon=True).start()


@router.get("")
def get(user: str = Depends(current_user)):
    st = state()
    return {"settings": settings(), "history": st["history"], "held": st["held"], "last_day": st["last_day"], "running": _run["on"]}


class Settings(BaseModel):
    enabled: bool
    time: str = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    wait: int = Field(ge=30, le=600)
    containers: List[str] = Field(default_factory=list, max_length=200)
    stacks: List[str] = Field(default_factory=list, max_length=200)


@router.put("/settings")
def save(body: Settings, request: Request, user: str = Depends(current_user)):
    import re
    if any(not re.match(NAME, n) for n in body.containers) or any(not re.match(STACK, n) for n in body.stacks):
        raise HTTPException(400, "Not a container or stack name")
    cfg = {**body.model_dump(), "containers": sorted(set(body.containers)), "stacks": sorted(set(body.stacks))}
    before = settings()
    store["cfg"] = cfg
    if cfg["enabled"] and (not before["enabled"] or cfg["time"] != before["time"]):
        st = state()                                 # switched on (or moved) after today's time: the first run is tomorrow
        if time.strftime("%H:%M") >= cfg["time"]:
            st["last_day"] = _today()
            _save_state(st)
    audit(user, request.client.host, "container_auto_update_settings", enabled=cfg["enabled"], time=cfg["time"], wait=cfg["wait"],
          containers=len(cfg["containers"]), stacks=len(cfg["stacks"]))
    return cfg


@router.post("/run")
def run_now(request: Request, user: str = Depends(current_user)):
    if _run["on"]:
        raise HTTPException(409, "Automatic updates are running already.")
    if not (settings()["containers"] or settings()["stacks"]):
        raise HTTPException(400, "Choose at least one container or stack first.")
    threading.Thread(target=run_once, args=(user, request.client.host), daemon=True).start()
    return {"started": True}


class Release(BaseModel):
    key: str = Field(pattern=r"^[cs]:[a-zA-Z0-9][a-zA-Z0-9_.-]{0,63}$")


@router.post("/release")
def release(body: Release, request: Request, user: str = Depends(current_user)):
    """Try again: the held update is tried at the next run."""
    st = state()
    if st["held"].pop(body.key, None) is None:
        raise HTTPException(404, "That update is not held.")
    _save_state(st)
    audit(user, request.client.host, "container_auto_update_release", target=body.key[2:])
    return {"ok": True}
