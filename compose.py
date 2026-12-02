"""Compose: Docker Compose projects on this machine. List them with their services, start, stop, restart, pull new
images, apply (up -d), read the log and view the compose file.

Docker access is the same as root, so everything goes through a root helper with a fixed set of verbs that works only
on projects Docker itself lists, using the compose files Docker recorded for them. It cannot create a project, run
`down`, remove volumes or images, or run a command inside a container.

6.74.0: stacks. Administrators can write a compose file here; a second helper, adminpanel-stacks, checks it, keeps it in
/srv/adminpanel-stacks/NAME and runs up -d / down for it (see the end of this file).
"""
import json, re, subprocess
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from auth import current_user
from audit import audit

router = APIRouter(prefix="/api/compose")

HELPER = "/usr/local/sbin/adminpanel-compose"
SUDO = "/usr/bin/sudo"
ENV = {"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LC_ALL": "C"}
NAME = r"^[a-z0-9][a-z0-9_-]{0,63}$"
TIMEOUT = {"start": 200, "stop": 200, "restart": 260, "pull": 920, "up": 620}


class Act(BaseModel):
    name: str = Field(pattern=NAME)
    action: Literal["start", "stop", "restart", "pull", "up"]


def run(*args, timeout=100):
    try:
        r = subprocess.run([SUDO, "-n", HELPER, *args], capture_output=True, text=True, errors="replace", timeout=timeout,
                           env=ENV, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        raise HTTPException(504, "Docker took too long to answer")
    if r.returncode != 0:
        raise HTTPException(400, ((r.stderr or r.stdout).strip() or "The Compose helper failed")[:300])
    return r


def checked(name):
    if not re.fullmatch(NAME, name or ""):
        raise HTTPException(400, "Invalid project name")
    return name


@router.get("")
def listing(user: str = Depends(current_user)):
    try:
        return json.loads(run("list", timeout=240).stdout)
    except ValueError:
        raise HTTPException(500, "The Compose helper returned something unexpected")


@router.post("/action")
def action(body: Act, request: Request, user: str = Depends(current_user)):
    try:
        out = run(body.action, body.name, timeout=TIMEOUT[body.action]).stdout
    except HTTPException:
        audit(user, request.client.host, "compose_" + body.action, target=body.name, ok=False)
        raise
    audit(user, request.client.host, "compose_" + body.action, target=body.name, ok=True)
    return {"ok": True, "output": out[-20000:]}


@router.get("/logs")
def logs(name: str, user: str = Depends(current_user)):
    return {"log": run("logs", checked(name), timeout=60).stdout}


@router.get("/file")
def file(name: str, user: str = Depends(current_user)):
    try:
        return json.loads(run("file", checked(name), timeout=40).stdout)
    except ValueError:
        raise HTTPException(500, "The Compose helper returned something unexpected")


# ---- 6.74.0: stacks, Compose files written in the panel's editor (Portainer's stacks). Administrators only (roles.ADMIN_ONLY:
# a stack file can hold passwords, and starting one is as strong as root). The checks themselves are in the root helper
# adminpanel-stacks, which checks the file again before every start, so the panel cannot be talked past them.
import threading
import containers

STACKS = "/usr/local/sbin/adminpanel-stacks"
MAX_YAML = 256 * 1024


def stacks_run(*args, text=None, timeout=120):
    try:
        r = subprocess.run([SUDO, "-n", STACKS, *args], capture_output=True, text=True, errors="replace", timeout=timeout, env=ENV,
                           input=text, stdin=None if text is not None else subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        raise HTTPException(504, "Docker took too long to answer")
    if r.returncode != 0:
        raise HTTPException(400, ((r.stderr or r.stdout).strip() or "The stacks helper failed")[:3000])
    return r


def _json(r):
    try:
        return json.loads(r.stdout)
    except ValueError:
        raise HTTPException(500, "The stacks helper returned something unexpected")


class StackText(BaseModel):
    name: str = Field(pattern=NAME)
    yaml: str = Field(min_length=1, max_length=MAX_YAML)


class StackName(BaseModel):
    name: str = Field(pattern=NAME)


@router.get("/stacks")
def stacks(user: str = Depends(current_user)):
    d = _json(stacks_run("list", timeout=60))
    try:
        import containericons                       # 6.76.0: the logo of each service, and of the stack (its first known one)
        for s in d.get("stacks", []):
            containericons.add_icons(s.get("services", []))
            s["icon"] = next((x["icon"] for x in s.get("services", []) if x.get("icon")), None)
        import imageupdates                         # 6.80.0: which of its containers have a newer image
        u = imageupdates.results().get("containers") or {}
        for s in d.get("stacks", []):
            for x in s.get("containers", []):
                x["update"] = (u.get(x.get("name", "")) or {}).get("status", "")
            s["updates"] = sum(1 for x in s.get("containers", []) if x["update"] in ("update", "downloaded"))
    except Exception:                                # a logo must never break the list
        pass
    return d


@router.get("/stacks/file")
def stack_file(name: str, user: str = Depends(current_user)):
    return {"name": checked(name), "yaml": stacks_run("read", name, timeout=20).stdout}


@router.post("/stacks/check")
def stack_check(body: StackText, user: str = Depends(current_user)):
    return _json(stacks_run("check", body.name, text=body.yaml, timeout=90))


@router.post("/stacks/save")
def stack_save(body: StackText, request: Request, user: str = Depends(current_user)):
    try:
        out = _json(stacks_run("save", body.name, user, text=body.yaml, timeout=90))
    except HTTPException as e:
        audit(user, request.client.host, "stack_save", target=body.name, ok=False, error=str(e.detail)[:200])
        raise
    audit(user, request.client.host, "stack_save", target=body.name, ok=True)
    return out


# 6.87.0: the ports each stack put on the Quick VPN ({name: [port, ...]}), so they go when the stack no longer asks for them
from store import PersistentDict
stack_vpn = PersistentDict("stack_vpn_ports")


def vpn_after(j, name, ip):
    """After a deploy or an update that worked: put the ports the stack asks for (x-adminpanel: vpn) on the VPN, and take
    off the ones it put there before but no longer asks for. Never fails the job; says what it did in its lines."""
    try:
        s = next((x for x in _json(stacks_run("list", timeout=60)).get("stacks", []) if x.get("name") == name), None)
    except HTTPException:
        return
    want = sorted(set(s.get("vpn") or [])) if s else []
    owned = list(stack_vpn.get(name) or [])
    if not want and not owned:
        return
    import vpnports
    v = vpnports.info()
    have = {p.get("port") for p in v.get("ports", [])}
    for p in [p for p in owned if p not in want]:
        try:
            if p in have:
                vpnports.remove(p, j["by"], ip)
            containers._feed(j, f"Port {p} is no longer on the VPN (the stack does not ask for it any more).")
        except HTTPException as e:
            containers._feed(j, f"Port {p} could not be taken off the VPN: {str(e.detail)[:200]}")
            continue
        owned.remove(p)
    if want and not v.get("vpn"):
        containers._feed(j, f"Quick VPN is not set up, so port {', '.join(map(str, want))} stays on this machine only. Set it up on the VPN page, then deploy again.")
    elif want:
        for p in want:
            if p in have:
                containers._feed(j, f"Port {p} is on the VPN: {v.get('address')}:{p}")
                continue
            try:
                vpnports.add(p, j["by"], ip)
                owned.append(p)
                containers._feed(j, f"Port {p} is now on the VPN: {v.get('address')}:{p}")
            except HTTPException as e:
                containers._feed(j, f"Port {p} could not be put on the VPN: {str(e.detail)[:200]}")
    if owned:
        stack_vpn[name] = sorted(set(owned))
    else:
        stack_vpn.pop(name, None)


def _up_worker(j, name, ip):
    try:
        p = subprocess.Popen([SUDO, "-n", STACKS, "up", name], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                             errors="replace", env=ENV, stdin=subprocess.DEVNULL)
        for line in p.stdout:
            containers._feed(j, line.rstrip("\n"))
        rc = p.wait(timeout=60)
    except Exception as e:
        rc = 1
        j["lines"].append(str(e)[:300])
    last = j["lines"][-1] if j["lines"] else ""
    if rc == 0:
        vpn_after(j, name, ip)                      # 6.87.0
    containers._finish(j, rc == 0, "" if rc == 0 else (last or "Deploying the stack failed"))
    audit(j["by"], ip, "stack_deploy", target=name, ok=rc == 0, **({} if rc == 0 else {"error": last[:200]}))


@router.post("/stacks/deploy")
def stack_deploy(body: StackName, request: Request, user: str = Depends(current_user)):
    """Starts `docker compose up -d` as a job (downloads can take minutes); follow it at /api/containers/jobs/ID."""
    j = containers._new_job("stack", "Deploy stack " + body.name, user)
    threading.Thread(target=_up_worker, args=(j, body.name, request.client.host), daemon=True).start()
    return {"job": j["id"]}


@router.get("/stacks/logs")
def stack_logs(name: str, tail: str = "300", since: int = 0, user: str = Depends(current_user)):
    """6.78.0: the log of every service of a stack; since (seconds since 1970) for following it, "now" to ask from next."""
    import time
    checked(name)
    if tail not in ("100", "300", "1000", "5000", "all") or not 0 <= since < 10 ** 11:
        raise HTTPException(400, "Invalid lines or time")
    now = int(time.time())
    return {"log": stacks_run("logs", name, tail, *([str(since)] if since else []), timeout=70).stdout, "now": now}


def _update_worker(j, name, ip):
    try:
        p = subprocess.Popen([SUDO, "-n", STACKS, "update", name], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                             errors="replace", env=ENV, stdin=subprocess.DEVNULL)
        for line in p.stdout:
            containers._feed(j, line.rstrip("\n"))
        rc = p.wait(timeout=60)
    except Exception as e:
        rc = 1
        j["lines"].append(str(e)[:300])
    last = j["lines"][-1] if j["lines"] else ""
    if rc == 0:
        vpn_after(j, name, ip)                      # 6.87.0
    containers._finish(j, rc == 0, "" if rc == 0 else (last or "Updating the stack failed"))
    if rc == 0:
        try:
            import imageupdates                     # 6.80.0: its containers' "update available" no longer holds
            imageupdates.forget(project=name)
        except Exception:
            pass
    audit(j["by"], ip, "stack_update", target=name, ok=rc == 0, **({} if rc == 0 else {"error": last[:200]}))


@router.post("/stacks/update")
def stack_update(body: StackName, request: Request, user: str = Depends(current_user)):
    """6.78.0: the newest images of every service (`docker compose pull`), then `up -d`, which makes again only the
    containers whose image changed. A job, followed at /api/containers/jobs/ID."""
    j = containers._new_job("stack", "Update stack " + body.name, user)
    threading.Thread(target=_update_worker, args=(j, body.name, request.client.host), daemon=True).start()
    return {"job": j["id"]}


@router.post("/stacks/down")
def stack_down(body: StackName, request: Request, user: str = Depends(current_user)):
    try:
        out = stacks_run("down", body.name, timeout=320).stdout
    except HTTPException as e:
        audit(user, request.client.host, "stack_down", target=body.name, ok=False, error=str(e.detail)[:200])
        raise
    audit(user, request.client.host, "stack_down", target=body.name, ok=True)
    return {"ok": True, "output": out[-20000:]}


@router.post("/stacks/delete")
def stack_delete(body: StackName, request: Request, user: str = Depends(current_user)):
    try:
        stacks_run("delete", body.name, timeout=60)
    except HTTPException as e:
        audit(user, request.client.host, "stack_delete", target=body.name, ok=False, error=str(e.detail)[:200])
        raise
    audit(user, request.client.host, "stack_delete", target=body.name, ok=True)
    gone = []
    for p in stack_vpn.get(body.name) or []:         # 6.87.0: the ports it put on the VPN go with it
        try:
            import vpnports
            vpnports.remove(p, user, request.client.host)
            gone.append(p)
        except HTTPException:
            pass
    stack_vpn.pop(body.name, None)
    return {"ok": True, "vpn_removed": gone}
