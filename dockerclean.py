"""Docker disk cleanup (6.97.0): /api/docker/cleanup, for the page Services, Docker disk.

GET shows what Docker uses and what could go, with sizes (the helper `adminpanel-dockerclean preview`). POST /run removes
exactly what was ticked, as a job followed at /api/containers/jobs/ID: stopped containers (not those of a Compose project),
images no container uses, volumes no container uses, and the unused build cache. The helper checks each one again just
before it goes and never forces. Volumes hold data, so choosing any needs the word "delete" typed. Administrators only
(roles.ADMIN_ONLY): Docker access is the same as root. Every run is in the audit log, with what went and the space freed."""
import json, subprocess, threading
from typing import List
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from auth import current_user
from audit import audit
import containers

router = APIRouter(prefix="/api/docker/cleanup")
SUDO = "/usr/bin/sudo"
HELPER = "/usr/local/sbin/adminpanel-dockerclean"
ENV = {"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LC_ALL": "C"}
ID = r"^(sha256:)?[0-9a-f]{12,64}$"
VOL = r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,254}$"
_running = {"on": False}
_lock = threading.Lock()


@router.get("")
def preview(user: str = Depends(current_user)):
    try:
        r = subprocess.run([SUDO, "-n", HELPER, "preview"], capture_output=True, text=True, errors="replace", timeout=660, env=ENV, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        raise HTTPException(504, "Docker took too long to say what it uses")
    if r.returncode != 0:
        raise HTTPException(400, ((r.stderr or r.stdout).strip() or "The cleanup helper failed")[:300])
    try:
        d = json.loads(r.stdout)
    except ValueError:
        raise HTTPException(500, "The cleanup helper returned something unexpected")
    d["running"] = _running["on"]
    return d


class Clean(BaseModel):
    containers: List[str] = Field(default_factory=list, max_length=2000)
    images: List[str] = Field(default_factory=list, max_length=2000)
    volumes: List[str] = Field(default_factory=list, max_length=2000)
    build_cache: bool = False
    confirm: str = Field("", max_length=20)          # "delete", typed, when volumes are chosen


def _worker(j, body, ip):
    result, ok = None, False
    try:
        p = subprocess.Popen([SUDO, "-n", HELPER, "clean"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                             text=True, errors="replace", env=ENV)
        p.stdin.write(json.dumps({k: getattr(body, k) for k in ("containers", "images", "volumes", "build_cache")}))
        p.stdin.close()
        for line in p.stdout:
            line = line.rstrip("\n")
            if line.startswith("RESULT "):
                try:
                    result = json.loads(line[7:])
                except ValueError:
                    pass
                continue
            containers._feed(j, line)
        code = p.wait(timeout=60)
        ok = code == 0
        err = "" if ok else ("Some could not be removed: see above." if code == 4 else (j["lines"][-1] if j["lines"] else "The cleanup helper failed"))
    except Exception as e:
        err = str(e)[:300]
        containers._feed(j, err)
    finally:
        _running["on"] = False
    containers._finish(j, ok, err, result)
    r = result or {}
    audit(j["by"], ip, "docker_cleanup", ok=ok, freed=r.get("freed", 0),
          removed={k: sum(1 for x in r.get("removed", []) if x["kind"] == k) for k in ("container", "image", "volume", "build cache")},
          volumes=[x["name"] for x in r.get("removed", []) if x["kind"] == "volume"][:50], **({} if ok else {"error": err[:200]}))


@router.post("/run")
def run(body: Clean, request: Request, user: str = Depends(current_user)):
    import re
    if any(not re.match(ID, x) for x in body.containers + body.images) or any(not re.match(VOL, x) for x in body.volumes):
        raise HTTPException(400, "Not a container, image or volume")
    if not (body.containers or body.images or body.volumes or body.build_cache):
        raise HTTPException(400, "Choose something to remove.")
    if body.volumes and body.confirm.strip().lower() != "delete":
        raise HTTPException(400, "Volumes hold data and cannot be brought back: type delete to remove them.")
    with _lock:
        if _running["on"]:
            raise HTTPException(409, "A cleanup is running already.")
        _running["on"] = True
    n = len(body.containers) + len(body.images) + len(body.volumes) + (1 if body.build_cache else 0)
    j = containers._new_job("cleanup", f"Free space: {n} thing{'s' if n != 1 else ''}", user)
    threading.Thread(target=_worker, args=(j, body, request.client.host), daemon=True).start()
    return {"job": j["id"]}


# ---- 6.98.0: container logs. Docker keeps a container's log forever unless a size limit is set, so one chatty app can fill
# the disk. The default for new containers is set in /etc/docker/daemon.json (read when Docker restarts); a container made
# before keeps its own setting until it is made again (Recreate carries the limits over since 6.98.0).
def _helper(*args, timeout=120):
    try:
        r = subprocess.run([SUDO, "-n", HELPER, *args], capture_output=True, text=True, errors="replace", timeout=timeout, env=ENV, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        raise HTTPException(504, "Docker took too long to answer")
    if r.returncode != 0:
        raise HTTPException(400, ((r.stderr or r.stdout).strip() or "The cleanup helper failed")[:300])
    try:
        return json.loads(r.stdout)
    except ValueError:
        raise HTTPException(500, "The cleanup helper returned something unexpected")


@router.get("/logs")
def logs(user: str = Depends(current_user)):
    return _helper("logs", timeout=180)


class EmptyLog(BaseModel):
    id: str = Field(pattern=r"^[0-9a-f]{64}$")


@router.post("/logs/empty")
def empty_log(body: EmptyLog, request: Request, user: str = Depends(current_user)):
    name = next((c["name"] for c in _helper("logs", timeout=180)["containers"] if c["id"] == body.id), "")
    if not name:
        raise HTTPException(404, "Docker has no such container")
    try:
        d = _helper("emptylog", body.id)
    except HTTPException as e:
        audit(user, request.client.host, "docker_log_empty", target=name[:100], ok=False, error=str(e.detail)[:200])
        raise
    audit(user, request.client.host, "docker_log_empty", target=name[:100], ok=True, freed=d.get("freed", 0))
    return d


class LogDefault(BaseModel):
    max_size: str = Field("", pattern=r"^([1-9][0-9]{0,3}[kmg])?$")     # "" removes the limit
    max_file: int = Field(3, ge=1, le=100)


@router.post("/logs/default")
def log_default(body: LogDefault, request: Request, user: str = Depends(current_user)):
    try:
        d = _helper("setlogs", body.max_size or "-", str(body.max_file))
    except HTTPException as e:
        audit(user, request.client.host, "docker_log_default", ok=False, max_size=body.max_size, max_file=body.max_file, error=str(e.detail)[:200])
        raise
    audit(user, request.client.host, "docker_log_default", ok=True, max_size=body.max_size, max_file=body.max_file)
    return d


class RestartDocker(BaseModel):
    confirm: str = Field("", max_length=20)


@router.post("/logs/restart-docker")
def restart_docker(body: RestartDocker, request: Request, user: str = Depends(current_user)):
    if body.confirm.strip().lower() != "restart":
        raise HTTPException(400, "Type restart to restart Docker.")
    try:
        d = _helper("restartdocker", timeout=330)
    except HTTPException as e:
        audit(user, request.client.host, "docker_restart", ok=False, error=str(e.detail)[:200])
        raise
    audit(user, request.client.host, "docker_restart", ok=True)
    return d
