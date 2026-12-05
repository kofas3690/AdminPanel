"""Update this server from the phone (6.62.0): POST and GET /api/mobile/v1/panel-update/run (contract section 32).

The phone's Fleet overview shows which servers run an older AdminPanel. With this, a server that is behind can be
updated from there: the phone asks that server to refresh its package lists and then install its updates (AdminPanel
included), as the server's own update job, the same one its Software updates page runs.

  * Who: the `updates_run` capability (operators and administrators on a full phone). When this server makes installing
    updates approval-only for phones (the approvals policy), it is refused here and the phone asks for an approval
    instead, as on its Updates screen.
  * The person types this server's host name to confirm. Idempotency-Key is required.
  * The two steps are followed here, in the background, so the phone can be closed. Installing AdminPanel restarts this
    panel; the install job keeps running (it is its own systemd unit), and the end is read from that job's files
    afterwards, so a restart in the middle does not lose the result.
  * Every start, finish and failure is in the audit log, with the phone."""
import socket, threading, time
from types import SimpleNamespace
from fastapi import Depends, HTTPException, Request
from pydantic import BaseModel, Field
import auth, roles, store
from audit import audit
from auth import current_user
from mobileapi import router, reply, require, idempotent, capabilities_for

state = store.PersistentDict("phone_selfupdate")
_lock = threading.RLock()
_thread = [None]
POLL = 2
STEP_LIMIT = 30 * 60
WORDS = {"update": "Refreshing the package lists", "upgrade": "Installing the updates"}


def host():
    return socket.gethostname()[:64]


def _job():
    import updates
    rc = updates.read("apt-job.rc")
    return {"id": updates.read("apt-job.id"), "kind": updates.read("apt-job.kind"), "running": updates.unit_active(),
            "rc": int(rc) if rc.lstrip("-").isdigit() else None}


def _who(request):
    ph = getattr(request.state, "phone", None) or {}
    return {"phone": ph.get("id", "")}


def _tell(ok, s):
    """6.62.2: the result as an alert on this server, so every phone learns it, also after the panel restarted."""
    try:
        import mobileevents
        if ok:
            mobileevents.emit("self_update_done", "ok", f"{host()} updated" + (f" to AdminPanel {s.get('version')}" if s.get("version") else ""),
                              f"From {s.get('from') or 'an older version'}; started by {s.get('by') or 'someone'} from a phone.", "host", None, "updates", None)
        else:
            mobileevents.emit("self_update_failed", "warning", f"Updating {host()} failed", (s.get("error") or "")[:300], "host", None, "updates", None)
    except Exception:
        pass


def _save(**kw):
    with _lock:
        state["run"] = {**(state.get("run") or {}), **kw}


def view():
    """The last update started from a phone, brought up to date from the job's own files."""
    s = dict(state.get("run") or {})
    if not s:
        return {"state": "none"}
    if s.get("state") == "running":
        j = _job()
        if s.get("step") == "upgrade" and s.get("upgrade_id") and j["id"] == s["upgrade_id"] and not j["running"] and j["rc"] is not None:
            from fleet import own_version
            ok = j["rc"] == 0
            s.update(state="done" if ok else "failed", finished=int(time.time()), version=own_version(),
                     error="" if ok else f"Installing the updates failed (exit status {j['rc']}).")
            _save(**s)
            audit(s.get("by", "-"), "-", "phone_selfupdate_done" if ok else "phone_selfupdate_failed", version=s["version"], returncode=j["rc"])
            _tell(ok, s)
        elif (s.get("step") == "update" and not (_thread[0] and _thread[0].is_alive()) and j["id"] == s.get("update_id")
              and not j["running"] and j["rc"] is not None):
            # the panel restarted while the lists were being refreshed, so the install was never started
            s.update(state="failed", finished=int(time.time()), error="The panel restarted before the updates were installed; nothing was installed. Start it again.")
            _save(**s)
            _tell(False, s)
        elif time.time() - s.get("changed", 0) > STEP_LIMIT + 120 and not j["running"]:
            s.update(state="failed", finished=int(time.time()), error="It stopped without finishing (the panel or the machine restarted?). Look at the Updates screen.")
            _save(**s)
            _tell(False, s)
    import updates
    out = {k: s.get(k) for k in ("state", "step", "started", "finished", "from", "version", "error", "by")}
    out["words"] = "Done" if s.get("state") == "done" else WORDS.get(s.get("step"), "")
    out["tail"] = [str(x)[:300] for x in updates.read_log()[-15:]] if s.get("state") in ("running", "failed") else []
    return out


def _follow(request_like, user, who):
    """Background: wait for the refresh, then start the install. The install's end is read later by view()."""
    import updates
    try:
        before, t = (state.get("run") or {}).get("update_id"), time.time()
        while time.time() - t < STEP_LIMIT:
            time.sleep(POLL)
            j = _job()
            if j["id"] == before and not j["running"] and j["rc"] is not None:
                break
        else:
            raise RuntimeError("Refreshing the package lists took more than 30 minutes.")
        if j["rc"] != 0:
            raise RuntimeError(f"Refreshing the package lists failed (exit status {j['rc']}). Nothing was installed.")
        updates.start("upgrade", request_like, user)
        _save(step="upgrade", upgrade_id=updates.read("apt-job.id"), changed=int(time.time()))
    except HTTPException as e:
        _save(state="failed", finished=int(time.time()), error=str(e.detail)[:300])
        audit(user, "-", "phone_selfupdate_failed", error=str(e.detail)[:200], **who)
        _tell(False, state.get("run") or {})
    except Exception as e:
        _save(state="failed", finished=int(time.time()), error=str(e)[:300] or "Something went wrong.")
        audit(user, "-", "phone_selfupdate_failed", error=str(e)[:200], **who)
        _tell(False, state.get("run") or {})


class RunBody(BaseModel):
    confirm: str = Field(default="", max_length=100)


@router.post("/panel-update/run")
def run(body: RunBody, request: Request, user: str = Depends(current_user)):
    import mobileapprovals, updates
    if mobileapprovals.required("updates_install") and _caps(request, user).get("approval_request"):
        raise HTTPException(403, "Installing updates from a phone needs an approval on this server. Ask for one on its Updates screen.")
    require(request, user, "updates_run")
    if body.confirm.strip().lower() != host().lower():
        raise HTTPException(400, f"Type this server's name ({host()}) to confirm.")
    who = _who(request)

    def make():
        if view().get("state") == "running":
            raise HTTPException(409, "This server is being updated already.")
        from fleet import own_version
        updates.start("update", request, user)                 # 409 if a job is running already
        now = int(time.time())
        state["run"] = {"state": "running", "step": "update", "update_id": updates.read("apt-job.id"), "started": now, "changed": now,
                        "from": own_version(), "by": user}
        audit(user, request.client.host, "phone_selfupdate_started", **who)
        like = SimpleNamespace(client=SimpleNamespace(host=request.client.host))
        _thread[0] = threading.Thread(target=_follow, args=(like, user, who), name="phone-selfupdate", daemon=True)
        _thread[0].start()
        return 202, {"started": True, "message": f"Updating {host()}. You can close the app; it goes on."}
    return idempotent(request, user, "panel-update-run", {"confirm": body.confirm.strip().lower()}, make)


@router.get("/panel-update/run")
def run_state(request: Request, user: str = Depends(current_user)):
    require(request, user, "view")
    return reply(request, view())


def _caps(request, user):
    ph = getattr(request.state, "phone", None)
    role = roles.role_of(auth.load_users().get(user))
    if ph and ph["ro"] and role:
        role = "viewer"
    return capabilities_for(role, bool(ph))


def run_info(request, user):
    """Added to GET /panel-update (6.62.0): this server's name, whether this phone may update it from Fleet overview,
    and the last update started from a phone."""
    caps = _caps(request, user)
    try:
        import mobileapprovals
        approval = mobileapprovals.required("updates_install")
    except Exception:
        approval = True
    # with the policy on, updates_run itself is off for phones; whoever may ask for an approval is told to
    import updates
    if updates.tool() == "dnf":          # 7.3.1: Upgrade all brings AdminPanel only from its dnf repository (7.8.0)
        import updatecheck
        if not updatecheck.dnf_repo_set_up():
            return {"host": host(), "can_update": False, "needs_approval": False, "run": view()}
    return {"host": host(), "can_update": bool(caps.get("updates_run")) and not approval,
            "needs_approval": approval and bool(caps.get("approval_request")), "run": view()}
