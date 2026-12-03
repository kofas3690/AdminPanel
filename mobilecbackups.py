"""Container and stack backups on the phone (6.95.0): /api/mobile/v1/container-backups, contract section 39.

The same backups as a container's Backups tab and a stack's Backups button in the web panel (cbackups.py, 6.92.0), and the
schedule's state (6.94.0). Like them, for administrators only, so `container_backups` is true only for an administrator on a
full phone. A phone can list the backups, back one up now and put one back; deleting a backup and changing the schedule stay
in the web panel. Putting back needs the container's or stack's name typed in `confirm`. Both run as jobs the phone follows
at /container-backups/jobs/{id}. Each needs an Idempotency-Key, and goes in the audit log with the phone besides the web's
own container_backup / container_restore entry."""
import json, re, threading
from fastapi import Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from typing import Literal
from audit import audit
from auth import current_user
from mobileapi import router, reply, require, idempotent
import cbackups, containers

KEEP_LAST = 20


def _overview(kind, name):
    try:
        d = json.loads(cbackups._run("clist", timeout=120).stdout)
    except ValueError:
        raise HTTPException(500, "The backup helper returned something unexpected")
    rows = [b for b in d.get("backups", []) if (not kind or b.get("kind") == kind) and (not name or b.get("name") == name)]
    rows.sort(key=lambda b: b.get("when", 0), reverse=True)
    cfg, st = cbackups.schedule_settings(), cbackups.schedule_state()
    mine = lambda r: (not kind or r.get("kind") == kind) and (not name or r.get("name") == name)
    sched = {k: cfg[k] for k in ("enabled", "time", "days", "keep", "stop")}
    sched["containers"], sched["stacks"] = list(cfg["containers"]), list(cfg["stacks"])
    if kind and name:
        sched["chosen"] = name in cfg["containers" if kind == "container" else "stacks"]
    failed = [{"kind": "container" if k.startswith("c:") else "stack", "name": k[2:], "t": v.get("t", 0), "why": v.get("why", "")}
              for k, v in sorted(st["failed"].items())]
    return {"connected": bool(d.get("connected")), "dest": d.get("dest", ""), "backups": rows[:100], "schedule": sched,
            "last": [r for r in st["history"] if mine(r)][:KEEP_LAST], "failed": [f for f in failed if mine(f)], "running": cbackups._srun["on"]}


@router.get("/container-backups")
def overview(request: Request, user: str = Depends(current_user), kind: str = Query("", pattern="^(container|stack)?$"), name: str = Query("", max_length=64)):
    require(request, user, "container_backups")
    if name and not kind:
        raise HTTPException(400, "Give the kind with the name")
    if name and not (cbackups.CNAME if kind == "container" else cbackups.SNAME).match(name):
        raise HTTPException(400, "Not a container or stack name")
    return reply(request, _overview(kind, name))


class RunAsk(BaseModel):
    kind: Literal["container", "stack"]
    name: str = Field(min_length=1, max_length=64)
    stop: bool = True


def _phone(request):
    return (getattr(request.state, "phone", None) or {}).get("id", "")


@router.post("/container-backups/run")
def run(body: RunAsk, request: Request, user: str = Depends(current_user)):
    require(request, user, "container_backups")
    if not (cbackups.CNAME if body.kind == "container" else cbackups.SNAME).match(body.name):
        raise HTTPException(400, "Not a container or stack name")

    def make():
        j = containers._new_job("backup", f"Back up {body.kind} {body.name}", user)
        args = ("cbackup", body.kind, body.name, "1" if body.stop else "0", user, cbackups._keep())
        threading.Thread(target=cbackups._worker, args=(j, args, request.client.host, "container_backup", f"{body.kind} {body.name}"), daemon=True).start()
        audit(user, request.client.host, "phone_container_backup", target=f"{body.kind} {body.name}", ok=True, phone=_phone(request), stop=body.stop)
        return 202, {"job": j["id"]}
    return idempotent(request, user, "container_backup", body.model_dump(), make)


class RestoreAsk(BaseModel):
    file: str = Field(pattern=cbackups.FILE)
    confirm: str = Field("", max_length=64)


@router.post("/container-backups/restore")
def restore(body: RestoreAsk, request: Request, user: str = Depends(current_user)):
    require(request, user, "container_backups")
    m = re.match(r"^adminpanel-ctr--(container|stack)--(.+)--\d{8}-\d{6}\.tar\.gz$", body.file)
    kind, name = m.group(1), m.group(2)
    if body.confirm.strip() != name:
        raise HTTPException(400, f"Type the {kind}'s name ({name}) to confirm.")

    def make():
        j = containers._new_job("backup", "Put back " + body.file, user)
        threading.Thread(target=cbackups._worker, args=(j, ("crestore", body.file, user), request.client.host, "container_restore", body.file), daemon=True).start()
        audit(user, request.client.host, "phone_container_restore", target=body.file, ok=True, phone=_phone(request))
        return 202, {"job": j["id"], "kind": kind, "name": name}
    return idempotent(request, user, "container_restore", {"file": body.file, "confirm": body.confirm.strip()}, make)


@router.get("/container-backups/jobs/{jid}")
def job(jid: str, request: Request, user: str = Depends(current_user)):
    """A backup or a put back: status running, done or failed, the last 40 lines, and the backup's file and size when done."""
    require(request, user, "container_backups")
    j = containers.JOBS.get(jid)
    if not j or j.get("kind") != "backup":
        raise HTTPException(404, "No such job (the panel may have restarted)")
    res = j.get("result") or {}
    return reply(request, {"id": j["id"], "title": j["title"], "status": j["status"], "lines": list(j["lines"])[-40:], "error": j["error"],
                           "started": j["started"], "ended": j["ended"],
                           "result": {"file": res.get("file", ""), "size": res.get("size", 0)} if isinstance(res, dict) and res.get("file") else None})
