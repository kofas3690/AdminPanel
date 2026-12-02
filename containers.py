"""Containers: Docker containers on this machine. List them, start, stop or restart one, read its log.

Docker access is the same as root, so everything goes through a root helper that allows only those four things and
only for a container id Docker itself lists. If Docker is not installed or its service is stopped the page says so.
"""
import json, subprocess
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Request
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
        return json.loads(run("list", timeout=60).stdout)
    except ValueError:
        raise HTTPException(500, "The Docker helper returned something unexpected")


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
    return d


@router.get("/logs")
def logs(id: str, user: str = Depends(current_user)):
    import re
    if not re.fullmatch(ID[1:-1], id):
        raise HTTPException(400, "Invalid container id")
    return {"log": run("logs", id, timeout=40).stdout}


# ---- 6.70.0: pull an image, run a new container, remove one (administrators only; see roles.ADMIN_WRITE)
# Pulling and starting can take minutes (a large image), so they run as a job that the page follows.
import threading, time, uuid
from collections import deque
from typing import List, Optional

JOBS = {}
_jobs_lock = threading.Lock()
IMAGE = r"^[a-zA-Z0-9][a-zA-Z0-9._/:@+-]{0,254}$"


def _new_job(kind, title, user):
    j = {"id": uuid.uuid4().hex[:16], "kind": kind, "title": title, "by": user, "status": "running", "lines": deque(maxlen=40),
         "started": int(time.time()), "ended": None, "error": "", "result": None}
    with _jobs_lock:
        JOBS[j["id"]] = j
        for old in sorted(JOBS.values(), key=lambda x: x["started"])[:-20]:     # keep the last 20
            JOBS.pop(old["id"], None)
    return j


def _finish(j, ok, error="", result=None):
    j.update(status="done" if ok else "failed", ended=int(time.time()), error=error[:300], result=result)


def _pull_worker(j, image, ip):
    try:
        p = subprocess.Popen([SUDO, "-n", HELPER, "pull", image], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                             errors="replace", env=ENV, stdin=subprocess.DEVNULL)
        for line in p.stdout:
            j["lines"].append(line.rstrip("\n")[:300])
        rc = p.wait(timeout=960)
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
    ip: Literal["", "0.0.0.0", "127.0.0.1", "::", "::1"] = ""     # nosec B104: the choices a person may pick for a published port, not a bind here


class Vol(BaseModel):
    source: str = Field(min_length=1, max_length=400)
    target: str = Field(min_length=2, max_length=400)
    read_only: bool = False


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


def _run_worker(j, spec, ip):
    try:
        r = subprocess.run([SUDO, "-n", HELPER, "run"], input=json.dumps(spec), capture_output=True, text=True, errors="replace",
                           timeout=960, env=ENV)
        ok, out, err = r.returncode == 0, r.stdout, (r.stderr or r.stdout).strip()
    except subprocess.TimeoutExpired:
        ok, out, err = False, "", "Starting took more than 16 minutes"
    cid = ""
    if ok:
        try:
            cid = json.loads(out).get("id", "")
        except ValueError:
            pass
    j["lines"].append(("Started " + (spec.get("name") or cid[:12])) if ok else err[-300:])
    _finish(j, ok, "" if ok else (err[-300:] or "docker run failed"), {"id": cid} if ok else None)
    audit(j["by"], ip, "container_run", target=(spec.get("name") or cid[:12] or "-")[:100], image=spec["image"][:200], ok=ok,
          **({} if ok else {"error": err[-200:]}))


@router.post("/run")
def run_new(body: RunSpec, request: Request, user: str = Depends(current_user)):
    spec = body.model_dump()
    spec["by"] = user
    for k in ("memory_mb", "cpus"):
        if not spec[k]:
            spec.pop(k)
    j = _new_job("run", "Start " + (body.name or body.image), user)
    threading.Thread(target=_run_worker, args=(j, spec, request.client.host), daemon=True).start()
    return {"job": j["id"]}


@router.get("/jobs/{jid}")
def job(jid: str, user: str = Depends(current_user)):
    j = JOBS.get(jid)
    if not j:
        raise HTTPException(404, "No such job (the panel may have restarted)")
    return {k: (list(v) if k == "lines" else v) for k, v in j.items()}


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
