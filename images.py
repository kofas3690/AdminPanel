"""Images: Docker images on this machine. List them with their size and whether a container uses them, remove an
image nothing uses, and prune dangling (untagged) images to free disk space.

Docker access is the same as root, so everything goes through a root helper that allows only those things, only for an
image id Docker itself lists, and never forces a removal.
"""
import json, subprocess
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from auth import current_user
from audit import audit

router = APIRouter(prefix="/api/images")

HELPER = "/usr/local/sbin/adminpanel-images"
SUDO = "/usr/bin/sudo"
ENV = {"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LC_ALL": "C"}
ID = r"^[0-9a-f]{64}$"


class Remove(BaseModel):
    id: str = Field(pattern=ID)


def run(*args, timeout=130):
    try:
        r = subprocess.run([SUDO, "-n", HELPER, *args], capture_output=True, text=True, errors="replace", timeout=timeout,
                           env=ENV, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        raise HTTPException(504, "Docker took too long to answer")
    if r.returncode != 0:
        raise HTTPException(400, ((r.stderr or r.stdout).strip() or "The images helper failed")[:300])
    return r


@router.get("")
def listing(user: str = Depends(current_user)):
    try:
        d = json.loads(run("list", timeout=90).stdout)
    except ValueError:
        raise HTTPException(500, "The images helper returned something unexpected")
    try:
        import containericons                       # 6.76.0: each image's logo, when one is known
        containericons.add_icons(d.get("images", []), key="repository")
    except Exception:                                # a logo must never break the list
        pass
    try:
        import imageupdates                          # 6.80.0: an image whose containers have a newer version waiting
        u = imageupdates.results().get("containers") or {}
        for im in d.get("images", []):
            st = [(u.get(n) or {}).get("status", "") for n in im.get("used_by") or []]
            im["update"] = "update" if "update" in st else "downloaded" if "downloaded" in st else ""
    except Exception:
        pass
    return d


@router.post("/remove")
def remove(body: Remove, request: Request, user: str = Depends(current_user)):
    try:
        run("remove", body.id)
    except HTTPException:
        audit(user, request.client.host, "image_remove", target=body.id[:12], ok=False)
        raise
    audit(user, request.client.host, "image_remove", target=body.id[:12], ok=True)
    return {"ok": True}


@router.post("/prune")
def prune(request: Request, user: str = Depends(current_user)):
    try:
        out = run("prune", timeout=310).stdout
    except HTTPException:
        audit(user, request.client.host, "image_prune", ok=False)
        raise
    audit(user, request.client.host, "image_prune", ok=True)
    return {"ok": True, "output": out}


# ---- 6.75.0: the Portainer-style page. Pulling a new image uses the Containers page's job (/api/containers/pull).
@router.get("/inspect")
def inspect(id: str, user: str = Depends(current_user)):
    import re
    if not re.fullmatch(ID, id or ""):
        raise HTTPException(400, "Invalid image id")
    try:
        return json.loads(run("inspect", id, timeout=60).stdout)
    except ValueError:
        raise HTTPException(500, "The images helper returned something unexpected")


@router.post("/prune-unused")
def prune_unused(request: Request, user: str = Depends(current_user)):
    """Every image no container uses (stopped ones count as using theirs). Administrators only (roles.ADMIN_WRITE)."""
    try:
        out = run("prune-unused", timeout=620).stdout
    except HTTPException:
        audit(user, request.client.host, "image_prune_unused", ok=False)
        raise
    audit(user, request.client.host, "image_prune_unused", ok=True)
    return {"ok": True, "output": out}
