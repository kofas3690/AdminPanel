"""App templates on the phone (6.90.0): /api/mobile/v1/templates (contract section 37).

The same templates as the web panel's "From a template" (apptemplates.py: the panel's own, the ready app + database
stacks, and the LinuxServer.io catalog), for administrators on a full phone (capability `templates`), as the New
container form and the Stacks editor are for administrators. A phone can
  * start a template as a container: the template's own settings, with the name, each port's number and who can reach
    it (all addresses, this machine only, or VPN only) and the variables' values chosen on the phone. A password the
    app wants is made on the phone, as the web page makes it in the browser. It goes through the same checks as the web's
    New container (containers.run_new and the Docker helper), as a job;
  * make a template a stack and deploy it: the stack file is written here as the web's "Make it a stack" writes it
    (passwords made on the server, kept in the file, readable by root only, seen on the web panel), saved through the
    stacks helper's checks, and deployed as a job. A phone never replaces a stack: a name in use is refused.
An app that needs what neither the form nor stacks offer (privileged mode, the host's network, devices...) cannot be
used, as on the web. Each start is in the audit log with the phone (phone_template_run, phone_template_stack), as well
as the web's own entries (container_run, stack_save, stack_deploy)."""
import re, threading
from typing import Dict, List, Literal
from fastapi import Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field
from auth import current_user
from audit import audit
from mobileapi import router, reply, require, idempotent
import apptemplates, containers

ID = re.compile(r"^[a-z0-9][a-z0-9_.-]{0,79}$")
SUMMARY = ("id", "title", "category", "about", "icon", "source", "kind", "needs", "stack_ok", "in_use")


def _all(user):
    return apptemplates.templates(user)


def _one(tid, user):
    if not ID.fullmatch(tid or ""):
        raise HTTPException(400, "Not a template id")
    d = _all(user)
    t = next((x for x in d["templates"] if x["id"] == tid), None)
    if not t:
        raise HTTPException(404, "There is no such template.")
    return d, t


def _suggest(t, user):
    """A free name: the template's own (a LinuxServer.io app as they name it), with -2, -3... when it is taken."""
    base = (t["id"].removeprefix("stack-") if t.get("kind") == "stack" else t["id"] if t.get("source") == "panel" else t["title"]).lower()
    base = re.sub(r"[^a-z0-9_-]+", "-", base).strip("-_")[:56] or "app"
    try:
        names = {c.get("name") for c in containers.listing(user).get("containers", [])}
        import compose
        names |= {s["name"] for s in compose.stacks(user).get("stacks", [])}
    except Exception:
        names = set()
    n, i = base, 2
    while n in names:
        n, i = f"{base}-{i}", i + 1
    return n


@router.get("/templates")
def list_templates(request: Request, user: str = Depends(current_user)):
    require(request, user, "templates")
    d = _all(user)
    return reply(request, {"vpn": d["vpn"], "vpn_address": d["vpn_address"], "lsio": d["lsio"],
                           "templates": [{k: t.get(k) for k in SUMMARY} for t in d["templates"]]})


@router.get("/templates/installed")
def installed(request: Request, user: str = Depends(current_user)):
    """7.9.108 (contract section 58; before /templates/{tid}, which would take "installed" for an id): the app store's Installed tab: each container as the store shows it."""
    require(request, user, "templates")
    import storeinstalled
    return reply(request, storeinstalled.installed(user))


@router.get("/templates/update-all")
def update_all_plan(request: Request, user: str = Depends(current_user)):
    """7.9.109 (contract section 59; before /templates/{tid}): what Update all would do: {apps: [{key, kind, how, id, name, title,
    icon, image, tag, why}], skipped: [{key, name, title, why}], checked, job: the one running or ""}."""
    require(request, user, "templates")
    require(request, user, "container_recreate")
    import updateall
    p = updateall.plan(user)
    r = updateall.running()
    p["job"] = r["id"] if r else ""
    return reply(request, p)


class UpdateAllAsk(BaseModel):
    model_config = ConfigDict(extra="forbid")
    keys: List[str] = Field(min_length=1, max_length=30)


@router.post("/templates/update-all")
def update_all(body: UpdateAllAsk, request: Request, user: str = Depends(current_user)):
    """7.9.109: Update all of these apps, one at a time: 202 {job}, followed with /templates/update-all/{job}."""
    require(request, user, "templates")
    require(request, user, "container_recreate")
    import updateall
    ph = getattr(request.state, "phone", None) or {}
    keys = updateall._keys(body.keys)

    def make():
        j = updateall.start(keys, user, request.client.host)
        audit(user, request.client.host, "phone_containers_update_all", count=len(keys), phone=ph.get("id", ""))
        return 202, {"job": j["id"]}
    return idempotent(request, user, "containers_update_all", {"keys": sorted(keys)}, make)


@router.get("/templates/update-all/{jid}")
def update_all_job(jid: str, request: Request, user: str = Depends(current_user)):
    """7.9.109: status running, done or failed; current {step, of, name}; steps [{key, name, title, how, tag, ok, rolled_back,
    error}]; the last 40 lines."""
    require(request, user, "templates")
    require(request, user, "container_recreate")
    import updateall
    j = containers.JOBS.get(jid) if len(jid) <= 32 else None
    if not j or j.get("kind") != "update-all":
        raise HTTPException(404, "No such Update all (the panel may have restarted)")
    return reply(request, updateall.view(j))


@router.get("/templates/{tid}")
def one_template(tid: str, request: Request, user: str = Depends(current_user)):
    require(request, user, "templates")
    d, t = _one(tid, user)
    out = {k: t.get(k) for k in SUMMARY + ("image", "docs", "note", "shm_mb", "ports", "volumes", "env", "extras")}
    out.update(name=_suggest(t, user), base=d["base"], vpn=d["vpn"], vpn_address=d["vpn_address"])
    return reply(request, out)


class PortChoice(BaseModel):
    host: int = Field(ge=1, le=65535)
    ip: Literal["", "127.0.0.1", "vpn"] = ""


class RunAsk(BaseModel):
    name: str = Field(pattern=r"^[a-zA-Z0-9][a-zA-Z0-9_.-]{0,62}$")
    ports: List[PortChoice] = Field(default_factory=list, max_length=20)
    env: Dict[str, str] = Field(default_factory=dict, max_length=100)


@router.post("/templates/{tid}/run")
def run_template(tid: str, body: RunAsk, request: Request, user: str = Depends(current_user)):
    require(request, user, "templates")
    d, t = _one(tid, user)
    if t.get("kind") == "stack":
        raise HTTPException(400, f"{t['title']} is a stack: make it a stack instead.")
    if t.get("needs"):
        raise HTTPException(400, f"{t['title']} needs {', '.join(t['needs'])}, which a container from this form does not get.")
    if len(body.ports) != len(t["ports"]):
        raise HTTPException(400, f"{t['title']} has {len(t['ports'])} ports; send a number and a choice for each.")
    names = {e["name"] for e in t["env"]}
    if set(body.env) - names:
        raise HTTPException(400, "Only the template's own variables can be given a value: " + ", ".join(sorted(set(body.env) - names))[:200])
    if any(len(v) > 4000 for v in body.env.values()):
        raise HTTPException(400, "A value is too long.")
    for e in t["env"]:
        if e["secret"] and not body.env.get(e["name"]):
            raise HTTPException(400, f"{e['name']} needs a password: the app makes one.")
    ph = getattr(request.state, "phone", None) or {}
    spec = {"image": t["image"], "name": body.name, "restart": "unless-stopped",
            "ports": [{"host": c.host, "container": p["container"], "proto": p["proto"], "ip": c.ip} for p, c in zip(t["ports"], body.ports)],
            "volumes": [{"source": v["source"].replace("{name}", body.name), "target": v["target"], "read_only": v["read_only"]} for v in t["volumes"]],
            "env": [[e["name"], body.env.get(e["name"], e["value"])] for e in t["env"]],
            "shm_mb": t.get("shm_mb")}
    try:
        run = containers.RunSpec(**spec)
    except Exception as e:
        raise HTTPException(400, f"These settings are refused: {str(e)[:250]}")

    def make():
        out = containers.run_new(run, request, user)
        audit(user, request.client.host, "phone_template_run", target=body.name, template=t["id"], ok=True, phone=ph.get("id", ""))
        return 202, {"job": out["job"], "name": body.name}
    return idempotent(request, user, "template_run:" + body.name, body.model_dump(), make)


class StackAsk(BaseModel):
    name: str = Field(pattern=r"^[a-z0-9][a-z0-9_-]{0,63}$")


@router.post("/templates/{tid}/stack")
def stack_template(tid: str, body: StackAsk, request: Request, user: str = Depends(current_user)):
    require(request, user, "templates")
    d, t = _one(tid, user)
    if not t.get("stack_ok"):
        raise HTTPException(400, f"{t['title']} needs {', '.join(t['needs'])}, which stacks do not offer either.")
    import compose
    if body.name in {s["name"] for s in compose.stacks(user).get("stacks", [])}:
        raise HTTPException(409, f"There is a stack called {body.name} already; a phone never replaces one. Choose another name.")
    ph = getattr(request.state, "phone", None) or {}

    def make():
        made = apptemplates.as_stack(apptemplates.StackAsk(id=t["id"], name=body.name), user)
        try:
            compose._json(compose.stacks_run("save", body.name, user, text=made["yaml"], timeout=90))
        except HTTPException as e:
            audit(user, request.client.host, "stack_save", target=body.name, ok=False, error=str(e.detail)[:200])
            raise
        audit(user, request.client.host, "stack_save", target=body.name, ok=True)
        j = containers._new_job("stack", "Deploy stack " + body.name, user)
        threading.Thread(target=compose._up_worker, args=(j, body.name, request.client.host), daemon=True).start()
        audit(user, request.client.host, "phone_template_stack", target=body.name, template=t["id"], ok=True, phone=ph.get("id", ""))
        return 202, {"job": j["id"], "name": body.name, "vpn_ports": made["vpn_ports"]}
    return idempotent(request, user, "template_stack:" + body.name, body.model_dump(), make)


@router.get("/templates/jobs/{jid}")
def template_job(jid: str, request: Request, user: str = Depends(current_user)):
    """A container start or a stack deploy: status running, done or failed, the last 40 lines, and the new container's id."""
    require(request, user, "templates")
    j = containers.JOBS.get(jid)
    if not j or j.get("kind") not in ("run", "stack"):
        raise HTTPException(404, "No such job (the panel may have restarted)")
    res = j.get("result") or {}
    return reply(request, {"id": j["id"], "title": j["title"], "status": j["status"], "lines": list(j["lines"])[-40:], "error": j["error"],
                           "container": res.get("id") if isinstance(res, dict) else None})
