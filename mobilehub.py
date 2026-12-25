"""The app store's Docker Hub on the phone (7.9.105): /api/mobile/v1/hub (contract section 56).

The web's app store (7.9.102, 7.9.103) for the phone, beside the templates the phone already has (section 37). For
administrators on a full phone (capability `templates`, as for templates), with `features.app_store`:
  GET  /hub/browse                  the most pulled images of Docker and well-known publishers, with categories and publishers
  GET  /hub/search?q=&page=         Docker Hub's search
  GET  /hub/tags?repo=&page=        an image's versions, each with the processors it is built for and whether this server's is one
  POST /hub/pull {image}            download one version, as a job
  GET  /hub/image?image=            after the download: the ports and folders the image declares, and a free name
  POST /hub/run {image, name, ports, volumes, env}   start it, as the web's New container does (the same checks), as a job
  GET  /hub/jobs/{id}               a download or a start: running, done or failed, and its last lines
Everything Docker Hub answers goes through dockerhub.py's checks (names, tags, the fixed hub.docker.com addresses). An image
is always docker.io/NAME:TAG as dockerhub.py makes it; nothing else is downloaded or started from here. A container's
folders are under /srv/apps/NAME, as the web fills them in. Each download and start is in the audit log with the phone
(phone_hub_pull, phone_hub_run) beside the web's own entries (container_pull, container_run)."""
import re, threading
from typing import Dict, List, Literal
from fastapi import Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field
from auth import current_user
from audit import audit
from mobileapi import router, reply, require, idempotent
import containers, dockerhub

IMAGE = re.compile(r"^docker\.io/((?:[a-z0-9]+(?:(?:[._]|__|-+)[a-z0-9]+)*/)?[a-z0-9]+(?:(?:[._]|__|-+)[a-z0-9]+)*):([A-Za-z0-9_][A-Za-z0-9_.-]{0,127})$")
TARGET = re.compile(r"^/[A-Za-z0-9_.@+/-]{0,250}$")


def _image(image):
    m = IMAGE.fullmatch(image or "")
    if not m or not dockerhub.REPO.fullmatch(m[1].removeprefix("library/")):
        raise HTTPException(400, "Not an image from Docker Hub (docker.io/NAME:TAG)")
    return m[1].removeprefix("library/"), m[2]


@router.get("/hub/browse")
def hub_browse(request: Request, user: str = Depends(current_user)):
    require(request, user, "templates")
    return reply(request, dockerhub.browse(user=user))


@router.get("/hub/search")
def hub_search(q: str, request: Request, page: int = 1, user: str = Depends(current_user)):
    require(request, user, "templates")
    return reply(request, dockerhub.search(q=q, page=page, user=user))


@router.get("/hub/tags")
def hub_tags(repo: str, request: Request, page: int = 1, user: str = Depends(current_user)):
    require(request, user, "templates")
    return reply(request, dockerhub.tags(repo=repo, page=page, user=user))


class PullAsk(BaseModel):
    model_config = ConfigDict(extra="forbid")              # nothing beyond these: no privileged, devices...
    image: str = Field(max_length=300)


@router.post("/hub/pull")
def hub_pull(body: PullAsk, request: Request, user: str = Depends(current_user)):
    require(request, user, "templates")
    _image(body.image)
    ph = getattr(request.state, "phone", None) or {}

    def make():
        j = containers._new_job("pull", "Download " + body.image, user)
        threading.Thread(target=containers._pull_worker, args=(j, body.image, request.client.host), daemon=True).start()
        audit(user, request.client.host, "phone_hub_pull", target=body.image, ok=True, phone=ph.get("id", ""))
        return 202, {"job": j["id"]}
    return idempotent(request, user, "hub_pull:" + body.image, body.model_dump(), make)


def _local(repo, tag, user):
    """The downloaded image's id, found by any of the names Docker or Podman list it under; None when not downloaded."""
    import images
    names = {f"{repo}:{tag}", f"docker.io/{repo}:{tag}", f"docker.io/library/{repo}:{tag}", f"library/{repo}:{tag}"}
    for im in images.listing(user=user).get("images", []):
        if names & set(im.get("tags") or []):
            return im.get("id")
    return None


def _free_name(repo, user):
    base = re.sub(r"[^a-z0-9_-]+", "-", repo.split("/")[-1].lower()).strip("-_")[:56] or "app"
    try:
        names = {c.get("name") for c in containers.listing(user).get("containers", [])}
    except Exception:
        names = set()
    n, i = base, 2
    while n in names:
        n, i = f"{base}-{i}", i + 1
    return n


def _folder(target):
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", target.rstrip("/").split("/")[-1] or "data")[:60] or "data"


@router.get("/hub/image")
def hub_image(image: str, request: Request, user: str = Depends(current_user)):
    """After the download: what the image itself declares (its EXPOSE and VOLUME lines), for the start form."""
    require(request, user, "templates")
    repo, tag = _image(image)
    iid = _local(repo, tag, user)
    import apptemplates
    t = apptemplates.templates(user)
    out = {"image": image, "downloaded": bool(iid), "name": _free_name(repo, user), "base": "/srv/apps",
           "vpn": t.get("vpn"), "vpn_address": t.get("vpn_address"), "ports": [], "volumes": []}
    if iid:
        import images
        c = images.inspect(id=iid, user=user)
        for p in c.get("ports") or []:
            m = re.fullmatch(r"(\d{1,5})(?:/(tcp|udp))?", str(p))
            if m and 1 <= int(m[1]) <= 65535:
                out["ports"].append({"container": int(m[1]), "proto": m[2] or "tcp"})
        out["volumes"] = [{"target": v, "folder": _folder(v)} for v in (c.get("volumes") or []) if isinstance(v, str) and TARGET.fullmatch(v) and v != "/"][:20]
        out["ports"] = out["ports"][:20]
    return reply(request, out)


class HubPort(BaseModel):
    model_config = ConfigDict(extra="forbid")              # nothing beyond these: no privileged, devices...
    host: int = Field(ge=1, le=65535)
    container: int = Field(ge=1, le=65535)
    proto: Literal["tcp", "udp"] = "tcp"
    ip: Literal["", "127.0.0.1", "vpn"] = ""


class RunAsk(BaseModel):
    model_config = ConfigDict(extra="forbid")              # nothing beyond these: no privileged, devices...
    image: str = Field(max_length=300)
    name: str = Field(pattern=r"^[a-zA-Z0-9][a-zA-Z0-9_.-]{0,62}$")
    ports: List[HubPort] = Field(default_factory=list, max_length=20)
    volumes: List[str] = Field(default_factory=list, max_length=20)            # the folders inside the container to keep
    env: Dict[str, str] = Field(default_factory=dict, max_length=50)


@router.post("/hub/run")
def hub_run(body: RunAsk, request: Request, user: str = Depends(current_user)):
    require(request, user, "templates")
    _image(body.image)
    for v in body.volumes:
        if not TARGET.fullmatch(v) or v == "/" or ".." in v.split("/"):
            raise HTTPException(400, "A folder inside the container is an absolute path, such as /config")
    for k, v in body.env.items():
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,99}", k) or len(v) > 4000:
            raise HTTPException(400, "A variable has a name of letters, digits and _, and a value of up to 4000 characters")
    ph = getattr(request.state, "phone", None) or {}
    spec = {"image": body.image, "name": body.name, "restart": "unless-stopped",
            "ports": [p.model_dump() for p in body.ports],
            "volumes": [{"source": f"/srv/apps/{body.name}/{_folder(v)}", "target": v, "read_only": False} for v in body.volumes],
            "env": [[k, v] for k, v in body.env.items()]}
    try:
        run = containers.RunSpec(**spec)
    except Exception as e:
        raise HTTPException(400, f"These settings are refused: {str(e)[:250]}")

    def make():
        out = containers.run_new(run, request, user)
        audit(user, request.client.host, "phone_hub_run", target=body.name, image=body.image, ok=True, phone=ph.get("id", ""))
        return 202, {"job": out["job"], "name": body.name}
    return idempotent(request, user, "hub_run:" + body.name, body.model_dump(), make)


@router.get("/hub/jobs/{jid}")
def hub_job(jid: str, request: Request, user: str = Depends(current_user)):
    require(request, user, "templates")
    j = containers.JOBS.get(jid)
    if not j or j.get("kind") not in ("pull", "run"):
        raise HTTPException(404, "No such job (the panel may have restarted)")
    res = j.get("result") or {}
    return reply(request, {"id": j["id"], "title": j["title"], "status": j["status"], "lines": list(j["lines"])[-40:], "error": j["error"],
                           "container": res.get("id") if isinstance(res, dict) else None})
