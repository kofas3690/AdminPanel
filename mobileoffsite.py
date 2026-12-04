"""The copy to another server on the phone (7.0.0): /api/mobile/v1/offsite, contract section 40.

The same copy as the "Copy to another server" section of the web panel's Backups page (offsite.py, 6.99.0): where the
backups go, whether that server's key is trusted, the last copies and their result, and Copy now, followed as a job at
/offsite/jobs/{id}. Like the web, for administrators only (the copy logs in to another server with its own key), so
`offsite` is true only for an administrator on a full phone. Setting it up (the server, its key, the schedule) stays in
the web panel, where the fingerprint can be compared and the key line copied. Neither the key nor the key line is sent to
the phone. Copy now needs an Idempotency-Key, and goes in the audit log with the phone besides the web's offsite_copy."""
import time
from fastapi import Depends, HTTPException, Request
from audit import audit
from auth import current_user
from mobileapi import router, reply, require, idempotent
import containers, offsite

HISTORY = 10


def _entry(h):
    return {k: h.get(k, d) for k, d in (("t", 0), ("secs", 0), ("by", ""), ("ok", False), ("sent_files", 0), ("sent_bytes", 0),
                                         ("deleted", 0), ("total_bytes", 0), ("files", 0), ("error", ""))}


def _overview():
    st = offsite.helper("status", timeout=60)
    c = st.get("config") or {}
    tr = st.get("trusted") or None
    last = st.get("last") or {}
    hist = [h for h in (st.get("history") or []) if isinstance(h, dict)][:HISTORY]
    ok_t = st.get("last_ok") or 0
    ready = bool(c.get("host")) and bool(tr)
    return {"set_up": ready, "enabled": bool(c.get("enabled")), "host": c.get("host", ""), "port": c.get("port", 22), "user": c.get("user", ""),
            "path": c.get("path", ""), "hour": c.get("hour", 4), "mirror": bool(c.get("mirror")), "bwlimit_kb": c.get("bwlimit_kb", 0),
            "trusted": {"key_type": tr.get("key_type", ""), "fingerprint": tr.get("fingerprint", "")} if tr else None,
            "last": _entry(last) if last else None, "last_ok": ok_t, "history": [_entry(h) for h in hist],
            "stale": bool(c.get("enabled") and ok_t and time.time() - ok_t > offsite.STALE),
            "running": bool(st.get("running") or offsite._run["on"]), "rsync": bool(st.get("rsync", True))}


@router.get("/offsite")
def overview(request: Request, user: str = Depends(current_user)):
    require(request, user, "offsite")
    return reply(request, _overview())


def _phone(request):
    return (getattr(request.state, "phone", None) or {}).get("id", "")


@router.post("/offsite/run")
def run(request: Request, user: str = Depends(current_user)):
    require(request, user, "offsite")

    def make():
        st = offsite.helper("status", timeout=60)
        if not (st.get("config") or {}).get("host") or not st.get("trusted"):
            raise HTTPException(400, "The copy to another server is not set up. Set the server and trust its key on the Backups page of the web panel.")
        if st.get("running"):
            raise HTTPException(409, "A copy to the other server is running already.")
        j = offsite.start(user, request.client.host)
        audit(user, request.client.host, "phone_offsite_copy", ok=True, phone=_phone(request))
        return 202, {"job": j["id"]}
    return idempotent(request, user, "offsite_copy", {}, make)


@router.get("/offsite/jobs/{jid}")
def job(jid: str, request: Request, user: str = Depends(current_user)):
    """A copy: status running, done or failed, the last 40 lines, and what was sent when it ended."""
    require(request, user, "offsite")
    j = containers.JOBS.get(jid)
    if not j or j.get("kind") != "offsite":
        raise HTTPException(404, "No such job (the panel may have restarted)")
    res = j.get("result")
    return reply(request, {"id": j["id"], "title": j["title"], "status": j["status"], "lines": list(j["lines"])[-40:], "error": j["error"],
                           "started": j["started"], "ended": j["ended"], "result": _entry(res) if isinstance(res, dict) and res else None})
