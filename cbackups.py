"""Container and stack backups (6.92.0): /api/containers/backups.

The backup helper (adminpanel-backup cbackup, clist, cdelete, crestore) saves a container's (or a stack's) folders and
named volumes into the same backup place as the server backup (local, a backup share or a disk), and puts them back
where they were, moving what is there now aside instead of deleting it. A backup and a restore run as jobs (minutes,
for big data), followed at /api/containers/jobs/ID like a download. For administrators (roles.ADMIN_ONLY), as the
backups and the containers' settings are. Every run is in the audit log."""
import json, re, subprocess, threading
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from auth import current_user
from audit import audit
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
    threading.Thread(target=_worker, args=(j, ("cbackup", body.kind, body.name, "1" if body.stop else "0", user), request.client.host,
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
