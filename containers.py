"""Containers: Docker containers on this machine. List them, start, stop or restart one, read its log.

Docker access is the same as root, so everything goes through a root helper that allows only those four things and
only for a container id Docker itself lists. If Docker is not installed or its service is stopped the page says so.
"""
import json, subprocess
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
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
