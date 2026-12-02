"""Stacks on the phone (6.89.0): /api/mobile/v1/stacks (contract section 36).

Stacks are for administrators in the web panel (their compose files can hold passwords), so they are for administrators
on the phone too, and only on a full (not read-only) phone: `stacks_view` to see them and their log, `stack_actions` to
deploy, update or take one down. The compose file itself never goes to the phone, and nothing here writes, edits or
deletes a stack: that stays in the Stacks editor. Deploy, update and take down run as jobs (a download can take
minutes); the phone follows one at /stacks/jobs/{id}. Each action needs an Idempotency-Key and is in the audit log with
the phone, as well as the job's own entry (stack_deploy, stack_update, stack_down)."""
import re, threading
from typing import Literal
from fastapi import Depends, HTTPException, Query, Request
from pydantic import BaseModel
from auth import current_user
from audit import audit
from mobileapi import router, reply, require, idempotent
import compose, containers

NAME = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")
TAILS = ("100", "300", "1000")
MAX_LINES = 1000


def _valid(name):
    if not NAME.fullmatch(name or ""):
        raise HTTPException(400, "Not a stack name")


def _auto():
    """6.88.0: (stacks updated automatically, stacks whose automatic update is held), or empty sets."""
    try:
        import autoupdate
        cfg, st = autoupdate.settings(), autoupdate.state()
        on = set(cfg["stacks"]) if cfg["enabled"] else set()
        return on, {k[2:] for k in st["held"] if k.startswith("s:")}
    except Exception:
        return set(), set()


def _vpn_address():
    try:
        import vpnports
        v = vpnports.info()
        return v.get("address", "") if v.get("vpn") else ""
    except Exception:
        return ""


def _row(s, auto_on, held, vpn_addr):
    cs = [{k: c.get(k, "") for k in ("id", "name", "service", "state", "status", "image", "update")} for c in s.get("containers", [])][:50]
    running = sum(1 for c in cs if c["state"] == "running")
    return {"name": s["name"], "status": str(s.get("status", ""))[:80], "running": running, "containers_total": len(cs),
            "services": [{"service": x.get("service", ""), "image": x.get("image", ""), "ports": list(x.get("ports") or [])[:20], "icon": x.get("icon")}
                         for x in s.get("services", [])][:50],
            "containers": cs, "icon": s.get("icon"), "updates": int(s.get("updates") or 0), "by": s.get("by", ""), "saved": s.get("saved"),
            "vpn": [f"{vpn_addr}:{p}" for p in s.get("vpn") or []] if vpn_addr else [],
            "auto_update": s["name"] in auto_on, "auto_update_held": s["name"] in held}


@router.get("/stacks")
def list_stacks(request: Request, user: str = Depends(current_user)):
    require(request, user, "stacks_view")
    d = compose.stacks(user)
    auto_on, held = _auto()
    vpn = _vpn_address()
    rows = [_row(s, auto_on, held, vpn) for s in d.get("stacks", [])]
    return reply(request, {"installed": bool(d.get("installed")), "compose": d.get("compose") is not False, "stacks": rows})


@router.get("/stacks/{name}/logs")
def stack_logs(name: str, request: Request, user: str = Depends(current_user), tail: str = Query("300"), since: int = Query(0, ge=0, lt=10 ** 11)):
    require(request, user, "stacks_view")
    _valid(name)
    if tail not in TAILS:
        raise HTTPException(400, "tail is 100, 300 or 1000")
    d = compose.stack_logs(name, tail, since, user)
    lines = d["log"].splitlines()
    return reply(request, {"lines": lines[-MAX_LINES:], "truncated": len(lines) > MAX_LINES, "now": d["now"]})


def _down_worker(j, name, ip):
    try:
        out = compose.stacks_run("down", name, timeout=320).stdout
        for line in out.splitlines()[-40:]:
            containers._feed(j, line)
        ok, err = True, ""
    except HTTPException as e:
        ok, err = False, str(e.detail)[:300]
        containers._feed(j, err)
    containers._finish(j, ok, err)
    audit(j["by"], ip, "stack_down", target=name, ok=ok, **({} if ok else {"error": err[:200]}))


class Action(BaseModel):
    action: Literal["deploy", "update", "down"]


@router.post("/stacks/{name}/action")
def stack_action(name: str, body: Action, request: Request, user: str = Depends(current_user)):
    require(request, user, "stack_actions")
    _valid(name)
    ph = getattr(request.state, "phone", None) or {}
    if name not in {s["name"] for s in compose.stacks(user).get("stacks", [])}:
        raise HTTPException(404, "There is no stack called " + name)

    def make():
        title = {"deploy": "Deploy stack ", "update": "Update stack ", "down": "Take down stack "}[body.action] + name
        j = containers._new_job("stack", title, user)
        worker = {"deploy": compose._up_worker, "update": compose._update_worker, "down": _down_worker}[body.action]
        threading.Thread(target=worker, args=(j, name, request.client.host), daemon=True).start()
        audit(user, request.client.host, "phone_stack_" + body.action, target=name, ok=True, phone=ph.get("id", ""))
        return 202, {"action": body.action, "job": j["id"]}
    return idempotent(request, user, "stack_action:" + name, body.model_dump(), make)


@router.get("/stacks/jobs/{jid}")
def stack_job(jid: str, request: Request, user: str = Depends(current_user)):
    """A deploy, update or take-down started from a phone (or the web): status running, done or failed, the last 40 lines."""
    require(request, user, "stacks_view")
    j = containers.JOBS.get(jid)
    if not j or j.get("kind") != "stack":
        raise HTTPException(404, "No such job (the panel may have restarted)")
    return reply(request, {"id": j["id"], "title": j["title"], "status": j["status"], "lines": list(j["lines"])[-40:], "error": j["error"],
                           "started": j["started"], "ended": j["ended"]})
