"""Containers: Docker containers on this machine. List them, start, stop or restart one, read its log.

Docker access is the same as root, so everything goes through a root helper that allows only those four things and
only for a container id Docker itself lists. If Docker is not installed or its service is stopped the page says so.
"""
import json, subprocess
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field
from auth import current_user
from audit import audit

router = APIRouter(prefix="/api/containers")

HELPER = "/usr/local/sbin/adminpanel-docker"
SUDO = "/usr/bin/sudo"
ENV = {"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LC_ALL": "C"}
ID = r"^[0-9a-f]{64}$"


class Act(BaseModel):
    id: str = Field(pattern=ID)
    action: Literal["start", "stop", "restart"]


def run(*args, timeout=100):
    try:
        r = subprocess.run([SUDO, "-n", HELPER, *args], capture_output=True, text=True, errors="replace", timeout=timeout,
                           env=ENV, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        raise HTTPException(504, "Docker took too long to answer")
    if r.returncode != 0:
        raise HTTPException(400, ((r.stderr or r.stdout).strip() or "The Docker helper failed")[:300])
    return r


@router.get("")
def listing(user: str = Depends(current_user)):
    try:
        d = json.loads(run("list", timeout=60).stdout)
    except ValueError:
        raise HTTPException(500, "The Docker helper returned something unexpected")
    try:
        import containericons                       # 6.76.0: each container's logo, when one is known
        containericons.add_icons(d.get("containers", []))
        d["logos_pending"] = containericons.pending()
    except Exception:                                # a logo must never break the list
        pass
    try:
        import imageupdates                          # 6.80.0: "update", "downloaded", "current"... from the last check
        u = imageupdates.results().get("containers") or {}
        for c in d.get("containers", []):
            c["update"] = (u.get(c.get("name", "")) or {}).get("status", "")
    except Exception:                                # nor must an update check
        pass
    return d


@router.post("/action")
def action(body: Act, request: Request, user: str = Depends(current_user)):
    try:
        run(body.action, body.id)
        ok = True
    except HTTPException:
        audit(user, request.client.host, "container_" + body.action, target=body.id[:12], ok=False)
        raise
    audit(user, request.client.host, "container_" + body.action, target=body.id[:12], ok=ok)
    return {"ok": True}


# ---- 6.69.0: the dashboard, one container's details, and live use. All only read.
def _json(*args, timeout=60):
    try:
        return json.loads(run(*args, timeout=timeout).stdout)
    except ValueError:
        raise HTTPException(500, "The Docker helper returned something unexpected")


def _valid(id):
    import re
    if not isinstance(id, str) or not re.fullmatch(ID[1:-1], id):
        raise HTTPException(400, "Invalid container id")


@router.get("/overview")
def overview(user: str = Depends(current_user)):
    """Counts and disk use for the dashboard at the top of the page."""
    return _json("overview", timeout=90)


@router.get("/stats")
def stats(user: str = Depends(current_user)):
    """CPU, memory, network and disk use of the running containers (one `docker stats` sample, about 2 seconds)."""
    return _json("stats", timeout=60)


@router.get("/inspect")
def inspect(id: str, user: str = Depends(current_user)):
    """One container's settings. The helper already hides secret-looking values; besides that, only administrators see
    the values of environment variables at all (Docker access is the same as root, and a value can be a password the
    name does not give away)."""
    _valid(id)
    d = _json("inspect", id, timeout=40)
    import auth, roles
    if roles.role_of(auth.load_users().get(user)) != "admin":
        d["env"] = [[name, "", True] for name, _v, _h in d.get("env", [])]
        d["env_values"] = False
    else:
        d["env_values"] = True
    try:
        import containericons                       # 6.77.0: the details page shows the app's logo too
        d["icon"] = containericons.pick(d.get("image", ""), dict(d.get("labels") or []).get("adminpanel.icon", ""))
    except Exception:                                # a logo must never break the page
        d["icon"] = None
    try:
        import imageupdates                          # 6.80.0: whether its image has a newer version
        u = (imageupdates.results().get("containers") or {}).get(d.get("name", "")) or {}
        d["update"] = {k: u.get(k, "") for k in ("status", "ref", "error")} if u else None
    except Exception:
        d["update"] = None
    return d


@router.get("/logs")
def logs(id: str, tail: str = "300", since: int = 0, user: str = Depends(current_user)):
    """6.77.0: tail is 100, 300, 1000, 5000 or all; since (seconds since 1970) gives only what came after it, which is
    how the details page follows a log. "now" is the time to ask from next."""
    import re
    if not re.fullmatch(ID[1:-1], id):
        raise HTTPException(400, "Invalid container id")
    if tail not in ("100", "300", "1000", "5000", "all") or not 0 <= since < 10 ** 11:
        raise HTTPException(400, "Invalid lines or time")
    now = int(time.time())
    args = ["logs", id, tail] + ([str(since)] if since else [])
    return {"log": run(*args, timeout=70).stdout, "now": now}


@router.get("/runs")
def runs(id: str, user: str = Depends(current_user)):
    """7.9.29: the runs of a container on a schedule, newest first (the last 50 in 31 days, from its service's journal):
    {name, unit, runs: [{run, start, end, seconds, status, exit_code, signal, reason, lines}]}. status is running, ok,
    failed, or unknown (the journal no longer has how it ended)."""
    import re
    if not re.fullmatch(ID[1:-1], id):
        raise HTTPException(400, "Invalid container id")
    try:
        return json.loads(run("runs", id, timeout=100).stdout)
    except ValueError:
        raise HTTPException(500, "The Docker helper returned something unexpected")


@router.get("/runlog")
def runlog(id: str, run_id: str = Query(..., alias="run"), user: str = Depends(current_user)):
    """7.9.29: what one run wrote, oldest first: {name, run, lines: [{t, text, systemd}], cut}. systemd marks its own lines."""
    import re
    if not re.fullmatch(ID[1:-1], id) or not re.fullmatch(r"[0-9a-f]{32}", run_id):
        raise HTTPException(400, "Invalid container or run")
    try:
        return json.loads(run("runlog", id, run_id, timeout=100).stdout)
    except ValueError:
        raise HTTPException(500, "The Docker helper returned something unexpected")


# ---- 6.70.0: pull an image, run a new container, remove one (administrators only; see roles.ADMIN_WRITE)
# Pulling and starting can take minutes (a large image), so they run as a job that the page follows.
import re, threading, time, uuid
from collections import deque
from typing import List, Optional

JOBS = {}
_jobs_lock = threading.Lock()
IMAGE = r"^[a-zA-Z0-9][a-zA-Z0-9._/:@+-]{0,254}$"


LAYER = re.compile(r"^\s*([0-9a-f]{12}):? (.+)$")          # docker pull "abc: Pull complete"; compose (6.74.0) " abc Pull complete"
DOWNLOADED = ("Download complete", "Verifying Checksum", "Extracting", "Pull complete", "Already exists")
EXTRACTED = ("Pull complete", "Already exists")


def _feed(j, line):
    """6.71.1: keeps the last lines, and the state of each layer of a download, so the page can say
    "4 of 9 parts downloaded" (Docker prints no amounts when it is not writing to a terminal)."""
    j["lines"].append(line[:300])
    m = LAYER.match(line)
    if m:
        state = m.group(2)
        if not state.startswith("Downloading") and not state.startswith("Waiting"):
            j["layers"][m.group(1)] = state
        else:
            j["layers"].setdefault(m.group(1), state)


def progress(j):
    layers = list(j["layers"].values())
    return {"parts": len(layers), "downloaded": sum(1 for s in layers if s.startswith(DOWNLOADED)),
            "unpacked": sum(1 for s in layers if s.startswith(EXTRACTED)),
            "seconds": int((j["ended"] or time.time()) - j["started"])}


def _new_job(kind, title, user):
    j = {"id": uuid.uuid4().hex[:16], "kind": kind, "title": title, "by": user, "status": "running", "lines": deque(maxlen=40),
         "layers": {}, "started": int(time.time()), "ended": None, "error": "", "result": None}
    with _jobs_lock:
        JOBS[j["id"]] = j
        for old in sorted((x for x in JOBS.values() if x["status"] != "running"), key=lambda x: x["started"])[:-20]:   # the last 20 ended (7.9.109: never a running one)
            JOBS.pop(old["id"], None)
    return j


def _finish(j, ok, error="", result=None):
    j.update(status="done" if ok else "failed", ended=int(time.time()), error=error[:300], result=result)


def _pull_worker(j, image, ip):
    try:
        p = subprocess.Popen([SUDO, "-n", HELPER, "pull", image], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                             errors="replace", env=ENV, stdin=subprocess.DEVNULL)
        for line in p.stdout:
            _feed(j, line.rstrip("\n"))
        rc = p.wait(timeout=60)
    except Exception as e:
        rc = 1
        j["lines"].append(str(e)[:300])
    last = j["lines"][-1] if j["lines"] else ""
    _finish(j, rc == 0, "" if rc == 0 else (last or "The download failed"))
    audit(j["by"], ip, "container_pull", target=image[:200], ok=rc == 0, **({} if rc == 0 else {"error": last[:200]}))


class Pull(BaseModel):
    image: str = Field(pattern=IMAGE)


@router.post("/pull")
def pull(body: Pull, request: Request, user: str = Depends(current_user)):
    j = _new_job("pull", "Download " + body.image, user)
    threading.Thread(target=_pull_worker, args=(j, body.image, request.client.host), daemon=True).start()
    return {"job": j["id"]}


class Port(BaseModel):
    host: int = Field(ge=1, le=65535)
    container: int = Field(ge=1, le=65535)
    proto: Literal["tcp", "udp"] = "tcp"
    ip: Literal["", "0.0.0.0", "127.0.0.1", "::", "::1", "vpn"] = ""     # nosec B104: the choices a person may pick for a published port, not a bind here
    # 6.81.0: "vpn" = published on 127.0.0.1, then passed on from the Quick VPN address (vpnports.py)


class Vol(BaseModel):
    source: str = Field(min_length=1, max_length=400)
    target: str = Field(min_length=2, max_length=400)
    read_only: bool = False


class Health(BaseModel):                                              # 7.9.18: a health check of its own
    model_config = ConfigDict(extra="forbid")
    cmd: str = Field(min_length=1, max_length=1000)
    interval: int = Field(30, ge=5, le=86400)
    timeout: int = Field(10, ge=1, le=3600)
    retries: int = Field(3, ge=1, le=100)
    start: int = Field(0, ge=0, le=86400)


class RunSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")          # privileged, cap_add, devices...: refused here already
    image: str = Field(pattern=IMAGE)
    name: str = Field("", pattern=r"^([a-zA-Z0-9][a-zA-Z0-9_.-]{0,62})?$")
    ports: List[Port] = Field(default_factory=list, max_length=20)
    volumes: List[Vol] = Field(default_factory=list, max_length=20)
    env: List[List[str]] = Field(default_factory=list, max_length=100)
    restart: Literal["no", "on-failure", "unless-stopped", "always"] = "unless-stopped"
    memory_mb: Optional[int] = Field(None, ge=0, le=1_000_000)
    cpus: Optional[float] = Field(None, ge=0, le=256)
    network: str = Field("", max_length=128)
    user: str = Field("", max_length=65)
    command: List[str] = Field(default_factory=list, max_length=50)
    shm_mb: Optional[int] = Field(None, ge=0, le=65536)              # 6.81.0: shared memory (/dev/shm) in MB
    service: bool = False                                            # 7.9.17: run by systemd (Podman's Quadlet)
    health: Optional[Health] = None
    schedule: Optional[str] = Field(None, max_length=100, pattern=r"^[A-Za-z0-9*:,./~ -]{1,100}$")   # 7.9.24: a systemd calendar time
    timeout: int = Field(0, ge=0, le=1440)          # 7.9.34, with a schedule: stopped after this many minutes (0: no limit)
    retries: int = Field(0, ge=0, le=3)             # 7.9.34: a failed run is tried again this many times
    retry_wait: int = Field(5, ge=1, le=120)        # 7.9.34: minutes between tries


def _run_worker(j, spec, ip, vpn_ports=()):
    # 6.71.1: the helper prints a download's progress line by line, then RESULT {"id": ...}
    cid, err = "", ""
    try:
        p = subprocess.Popen([SUDO, "-n", HELPER, "run"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                             text=True, errors="replace", env=ENV)
        p.stdin.write(json.dumps(spec))
        p.stdin.close()
        for line in p.stdout:
            line = line.rstrip("\n")
            if line.startswith("RESULT "):
                try:
                    cid = json.loads(line[7:]).get("id", "")
                except ValueError:
                    pass
                continue
            _feed(j, line)
        ok = p.wait(timeout=60) == 0
    except Exception as e:
        ok = False
        _feed(j, str(e)[:300])
    if not ok:
        err = j["lines"][-1] if j["lines"] else "docker run failed"
    else:
        _feed(j, "Started " + (spec.get("name") or cid[:12]))
        for port in vpn_ports:                       # 6.81.0: "VPN only": now pass the port on from the VPN address
            try:
                import vpnports
                out = vpnports.add(port, j["by"], ip)
                _feed(j, f"Port {port} is on the VPN: {out.get('address')}:{port}")
            except HTTPException as e:
                _feed(j, f"The container runs, but port {port} could not be put on the VPN: {str(e.detail)[:200]}")
    _finish(j, ok, err, {"id": cid} if ok else None)
    audit(j["by"], ip, "container_run", target=(spec.get("name") or cid[:12] or "-")[:100], image=spec["image"][:200], ok=ok,
          **({} if ok else {"error": err[-200:]}))


@router.post("/run")
def run_new(body: RunSpec, request: Request, user: str = Depends(current_user)):
    spec = body.model_dump()
    spec["by"] = user
    for k in ("memory_mb", "cpus", "shm_mb"):
        if not spec[k]:
            spec.pop(k)
    if not spec["service"]:
        spec.pop("service")
    if not spec["health"]:
        spec.pop("health")
    if not spec["schedule"]:
        spec.pop("schedule")
        for k in ("timeout", "retries", "retry_wait"):           # 7.9.34: only with a schedule
            spec.pop(k)
    vpn_ports = [p["host"] for p in spec["ports"] if p["ip"] == "vpn"]
    if vpn_ports:                                    # 6.81.0: checked before anything starts
        if any(p["proto"] != "tcp" for p in spec["ports"] if p["ip"] == "vpn"):
            raise HTTPException(400, "Only TCP ports can be on the VPN only.")
        import vpnports
        v = vpnports.info()
        if not v.get("vpn"):
            raise HTTPException(400, "Quick VPN is not set up on this server, so a port cannot be on the VPN only. Set it up on the VPN page first.")
        taken = sorted(set(vpn_ports) & {x["port"] for x in v.get("ports", [])})
        if taken:
            raise HTTPException(400, f"Port {taken[0]} is on the VPN already, for another container. Choose another port on this machine.")
        for p in spec["ports"]:
            if p["ip"] == "vpn":
                p["ip"] = "127.0.0.1"
    j = _new_job("run", "Start " + (body.name or body.image), user)
    threading.Thread(target=_run_worker, args=(j, spec, request.client.host, vpn_ports), daemon=True).start()
    return {"job": j["id"]}


def _recreate_worker(j, cid, name, ip, verb="recreate", tag=None):
    new_id, unchanged = "", False
    try:
        p = subprocess.Popen([SUDO, "-n", HELPER, verb, cid, j["by"], *([tag] if verb == "version" and tag else [])], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                             errors="replace", env=ENV, stdin=subprocess.DEVNULL)
        for line in p.stdout:
            line = line.rstrip("\n")
            if line.startswith("RESULT "):
                try:
                    res = json.loads(line[7:])
                    new_id, unchanged = str(res.get("id", "")), res.get("unchanged") is True
                except ValueError:
                    pass
                continue
            _feed(j, line)
        ok = p.wait(timeout=60) == 0
    except Exception as e:
        ok = False
        _feed(j, str(e)[:300])
    err = "" if ok else (j["lines"][-1] if j["lines"] else "Making it a service failed" if verb == "make-service" else "Recreating failed")
    _finish(j, ok, err, {"id": new_id, "unchanged": unchanged} if ok else None)
    if verb == "make-service":                       # 7.9.19
        audit(j["by"], ip, "container_make_service", target=name[:100], ok=ok, **({} if ok else {"error": err[-200:]}))
        return
    if ok:
        try:
            import imageupdates                      # 6.80.0: its "update available" no longer holds
            imageupdates.forget([name])
        except Exception:
            pass
        if verb == "version":
            try:
                import containerversions             # 7.9.107: its newer versions are looked at again
                containerversions.forget()
            except Exception:
                pass
    if verb == "version":                            # 7.9.107
        audit(j["by"], ip, "container_version", target=name[:100], tag=str(tag)[:128], ok=ok, **({} if ok else {"error": err[-200:]}))
        return
    audit(j["by"], ip, "container_recreate", target=name[:100], ok=ok, **({"unchanged": True} if unchanged else {}), **({} if ok else {"error": err[-200:]}))


class Recreate(BaseModel):
    id: str = Field(pattern=ID)


@router.post("/recreate")
def recreate(body: Recreate, request: Request, user: str = Depends(current_user)):
    """6.77.0: pull the newest version of the container's image and recreate it with the same settings, as a job.
    Administrators only (roles.ADMIN_WRITE). The helper refuses a container whose settings it cannot carry over."""
    name = next((c["name"] for c in listing(user).get("containers", []) if c["id"] == body.id), "")
    if not name:
        raise HTTPException(404, "Docker has no such container")
    j = _new_job("recreate", "Recreate " + name, user)
    threading.Thread(target=_recreate_worker, args=(j, body.id, name, request.client.host), daemon=True).start()
    return {"job": j["id"]}


@router.post("/make-service")
def make_service(body: Recreate, request: Request, user: str = Depends(current_user)):
    """7.9.19: a Podman container becomes a systemd service (Quadlet) with the same settings, as a job. Administrators
    only (roles.ADMIN_WRITE). The helper refuses what Recreate would refuse, and puts the container back on failure."""
    name = next((c["name"] for c in listing(user).get("containers", []) if c["id"] == body.id), "")
    if not name:
        raise HTTPException(404, "Docker has no such container")
    j = _new_job("make-service", "Make " + name + " a service", user)
    threading.Thread(target=_recreate_worker, args=(j, body.id, name, request.client.host, "make-service"), daemon=True).start()
    return {"job": j["id"]}


def _view(j):
    out = {k: (list(v) if k == "lines" else v) for k, v in j.items() if k != "layers"}
    out["progress"] = progress(j)
    return out


@router.get("/jobs/{jid}")
def job(jid: str, user: str = Depends(current_user)):
    j = JOBS.get(jid)
    if not j:
        raise HTTPException(404, "No such job (the panel may have restarted)")
    return _view(j)


@router.get("/jobs")
def jobs(user: str = Depends(current_user)):
    """6.71.1: downloads and starts that are running (first), or ended in the last 30 minutes, newest first, so the page can
    pick them up again after you went to another page."""
    now = time.time()
    with _jobs_lock:
        js = [j for j in JOBS.values() if j["status"] == "running" or (j["ended"] or now) > now - 1800]
    return {"jobs": [_view(j) for j in sorted(js, key=lambda x: (x["status"] != "running", -x["started"]))]}


class Limits(BaseModel):
    """6.96.0: what to change; a field left out stays as it is. A limit can be set, raised or lowered, not removed."""
    id: str = Field(pattern=ID)
    memory_mb: Optional[int] = Field(None, ge=6, le=16_777_216)
    cpus: Optional[float] = Field(None, ge=0.01, le=1024)
    restart: Optional[Literal["no", "on-failure", "unless-stopped", "always"]] = None
    restart_max: int = Field(0, ge=0, le=999)


@router.post("/limits")
def limits(body: Limits, request: Request, user: str = Depends(current_user)):
    """6.96.0: change a container's memory and CPU limits and its restart policy in place (docker update), without
    recreating it. Administrators only (roles.ADMIN_WRITE). The helper refuses a Compose container, a memory limit
    below what it uses now, and a restart policy for a container that removes itself when it stops."""
    name = next((c["name"] for c in listing(user).get("containers", []) if c["id"] == body.id), "")
    if not name:
        raise HTTPException(404, "Docker has no such container")
    restart = "-" if body.restart is None else body.restart + (f":{body.restart_max}" if body.restart == "on-failure" and body.restart_max else "")
    args = ("limits", body.id, "-" if body.memory_mb is None else str(body.memory_mb), "-" if body.cpus is None else f"{round(body.cpus, 2):g}", restart)
    what = {k: v for k, v in (("memory_mb", body.memory_mb), ("cpus", body.cpus), ("restart", None if body.restart is None else restart)) if v is not None}
    try:
        r = run(*args, timeout=90)
    except HTTPException as e:
        audit(user, request.client.host, "container_limits", target=name[:100], ok=False, error=str(e.detail)[:200], **what)
        raise
    audit(user, request.client.host, "container_limits", target=name[:100], ok=True, **what)
    try:
        return json.loads(r.stdout)
    except ValueError:
        return {"ok": True}


class Schedule(BaseModel):
    id: str = Field(pattern=ID)
    schedule: str = Field(max_length=100, pattern=r"^([A-Za-z0-9*:,./~ -]{1,100}|off)$")   # a systemd calendar time, or off


@router.post("/schedule")
def schedule(body: Schedule, request: Request, user: str = Depends(current_user)):
    """7.9.24: change when a scheduled container runs, or end its schedule ("off"; the container stays). Administrators
    only (roles.ADMIN_WRITE). systemd itself checks the time (systemd-analyze calendar)."""
    name = next((c["name"] for c in listing(user).get("containers", []) if c["id"] == body.id), "")
    if not name:
        raise HTTPException(404, "Docker has no such container")
    try:
        r = run("schedule", body.id, body.schedule, timeout=90)
    except HTTPException as e:
        audit(user, request.client.host, "container_schedule", target=name[:100], ok=False, schedule=body.schedule, error=str(e.detail)[:200])
        raise
    audit(user, request.client.host, "container_schedule", target=name[:100], ok=True, schedule=body.schedule)
    try:
        return json.loads(r.stdout)
    except ValueError:
        return {"ok": True}


class JobLimits(BaseModel):
    id: str = Field(pattern=ID)
    timeout: int = Field(0, ge=0, le=1440)
    retries: int = Field(0, ge=0, le=3)
    retry_wait: int = Field(5, ge=1, le=120)


@router.post("/joblimits")
def joblimits(body: JobLimits, request: Request, user: str = Depends(current_user)):
    """7.9.34: a scheduled container's time limit and retries (0 and 0: none). Administrators only (roles.ADMIN_WRITE)."""
    name = next((c["name"] for c in listing(user).get("containers", []) if c["id"] == body.id), "")
    if not name:
        raise HTTPException(404, "Docker has no such container")
    try:
        r = run("joblimits", body.id, str(body.timeout), str(body.retries), str(body.retry_wait), timeout=90)
    except HTTPException as e:
        audit(user, request.client.host, "container_joblimits", target=name[:100], ok=False, error=str(e.detail)[:200])
        raise
    audit(user, request.client.host, "container_joblimits", target=name[:100], ok=True, timeout=body.timeout, retries=body.retries,
          retry_wait=body.retry_wait)
    try:
        return json.loads(r.stdout)
    except ValueError:
        return {"ok": True}


class Remove(BaseModel):
    id: str = Field(pattern=ID)
    name: str = Field(min_length=1, max_length=200)          # typed by the person, must be the container's name


@router.post("/remove")
def remove(body: Remove, request: Request, user: str = Depends(current_user)):
    names = {c["id"]: c["name"] for c in listing(user).get("containers", [])}
    if body.id not in names:
        raise HTTPException(404, "Docker has no such container")
    if body.name != names[body.id]:
        raise HTTPException(400, f"Type the container's name exactly ({names[body.id]}) to remove it")
    try:
        run("remove", body.id, timeout=90)
    except HTTPException as e:
        audit(user, request.client.host, "container_remove", target=names[body.id][:100], ok=False, error=str(e.detail)[:200])
        raise
    audit(user, request.client.host, "container_remove", target=names[body.id][:100], ok=True)
    return {"ok": True}


# ---- 6.71.0: a console inside a running container (administrators only: roles.ADMIN_ONLY)
# The same plumbing as the Terminal (a pseudo-terminal, the browser's xterm.js), but the program is the Docker helper's
# `exec`, which refuses containers whose shell would be a shell on this machine. At most 3 consoles at a time, 2 per
# person; a console closes after 15 minutes without typing, and when the person signs out.
import asyncio, os, pty
from fastapi import WebSocket
CONSOLE_MAX, CONSOLE_PER_USER, CONSOLE_IDLE = 3, 2, 15 * 60
consoles = {}
SETSID = "/usr/bin/setsid"
TERM_ENV = dict(ENV, TERM="xterm-256color", LANG="C.UTF-8")


@router.websocket("/console")
async def console(ws: WebSocket, id: str = "", shell: str = "auto", cols: int = 80, rows: int = 24):
    from logs import ws_user, origin_ok
    from terminal import clamp, set_size, write_all
    import re
    user = ws_user(ws)
    if user is None or not origin_ok(ws) or not re.fullmatch(ID[1:-1], id) or shell not in ("auto", "bash", "sh", "ash"):
        await ws.close(code=1008)
        return
    if sum(consoles.values()) >= CONSOLE_MAX or consoles.get(user, 0) >= CONSOLE_PER_USER:
        await ws.close(code=1013)
        return
    consoles[user] = consoles.get(user, 0) + 1

    def release():
        consoles[user] -= 1
        if consoles[user] <= 0:
            del consoles[user]

    try:
        await ws.accept()
    except Exception:
        release()
        return
    name = id[:12]
    try:
        for c in listing(user).get("containers", []):
            if c["id"] == id:
                name = c["name"]
    except HTTPException:
        pass
    started = last_input = time.time()
    loop = asyncio.get_running_loop()
    queue = asyncio.Queue()
    master = slave = -1
    proc, tasks, reading = None, [], [False]

    def on_readable():
        try:
            data = os.read(master, 65536)
        except BlockingIOError:
            return
        except OSError:
            data = b""
        queue.put_nowait(data)
        if not data or queue.qsize() > 64:
            stop_reading()

    def start_reading():
        if not reading[0]:
            loop.add_reader(master, on_readable)
            reading[0] = True

    def stop_reading():
        if reading[0]:
            loop.remove_reader(master)
            reading[0] = False

    async def pump_out():
        while True:
            data = await queue.get()
            if not data:
                return
            await ws.send_bytes(data)
            if queue.qsize() < 16:
                start_reading()

    async def pump_in():
        nonlocal last_input
        while True:
            msg = await ws.receive()
            if msg["type"] == "websocket.disconnect":
                return
            if msg.get("bytes") is not None:
                last_input = time.time()
                await write_all(master, msg["bytes"])
            elif msg.get("text") is not None:
                try:
                    c = json.loads(msg["text"])
                    if c.get("type") == "resize":
                        set_size(master, clamp(c["rows"]), clamp(c["cols"]))
                except Exception:
                    pass

    async def watchdog():
        while True:
            await asyncio.sleep(15)
            if ws_user(ws) is None or time.time() - last_input > CONSOLE_IDLE:
                return

    try:
        master, slave = pty.openpty()
        os.set_blocking(master, False)
        set_size(master, clamp(rows), clamp(cols))
        proc = await asyncio.create_subprocess_exec(SETSID, "--ctty", SUDO, "-n", HELPER, "exec", id, shell,
                                                    stdin=slave, stdout=slave, stderr=slave, env=TERM_ENV)
        os.close(slave)
        slave = -1
        audit(user, ws.client.host, "container_console_open", target=name[:100], program=shell)
        start_reading()
        tasks = [asyncio.create_task(c()) for c in (pump_out, pump_in, watchdog)]
        await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
    finally:
        for t in tasks:
            t.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        stop_reading()
        if proc is not None and proc.returncode is None:
            try:
                proc.terminate()
                await asyncio.wait_for(proc.wait(), 5)
            except asyncio.TimeoutError:
                proc.kill()
                await proc.wait()
            except ProcessLookupError:
                pass
        for fd in (master, slave):
            if fd != -1:
                os.close(fd)
        release()
        if proc is not None:
            audit(user, ws.client.host, "container_console_close", target=name[:100], seconds=int(time.time() - started))
        try:
            await ws.close()
        except Exception:
            pass
