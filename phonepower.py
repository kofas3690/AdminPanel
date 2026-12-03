"""Restart and shut down the server from the phone app (6.93.0): /api/mobile/v1/power, and its web switch /api/power/phones.

Until 6.93.0 a phone could restart the server only through a two-person approval (mobileapprovals), which a server with a
single administrator can never give. Now an administrator can switch on, in the web panel (Scheduled reboot page), "Let
administrators restart and shut down this server from the phone app". With the switch on, an administrator on a full phone
restarts or shuts down at once, after typing the server's name, as on the web's Overview page. With it off, the phone asks
for an approval instead (reboot, and since 6.93.0 poweroff). Operators, viewers and read-only phones never do it directly.

  * Off by default. If the switch cannot be read the answer is "off": an unreadable switch must never open anything.
  * Nothing starts while a software update (apt or dpkg) is running, and the sudo rule is checked before the answer.
  * The command runs a few seconds after the answer has been sent, because the panel stops with the machine.
  * Idempotency-Key is required, so a retried request never restarts the server twice.
  * Every attempt is in the audit log with the phone (power_action, power_refused, power_failed)."""
import socket, threading
from pathlib import Path
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
import auth, roles, store
from audit import audit
from auth import current_user
from mobileapi import router as v1, reply, require, idempotent
import mobileapi

web = APIRouter(prefix="/api/power/phones")
WORDS = {"reboot": "restarting", "poweroff": "shutting down"}

with store._lock:
    store._conn.execute("CREATE TABLE IF NOT EXISTS phone_power (id INTEGER PRIMARY KEY CHECK (id = 1), enabled INTEGER NOT NULL)")
    store._conn.commit()


def enabled():
    try:
        with store._lock:
            r = store._conn.execute("SELECT enabled FROM phone_power WHERE id=1").fetchall()
            store._conn.commit()
        return bool(r and r[0][0])
    except Exception:
        return False


class Switch(BaseModel):
    enabled: bool


@web.get("")
def get_switch(user: str = Depends(current_user)):
    return {"enabled": enabled()}


@web.put("")
def set_switch(body: Switch, request: Request, user: str = Depends(current_user)):
    with store._lock:
        store._conn.execute("INSERT OR REPLACE INTO phone_power (id, enabled) VALUES (1, ?)", (int(body.enabled),))
        store._conn.commit()
    audit(user, request.client.host, "phone_power_setting", enabled=bool(body.enabled))
    return {"enabled": enabled()}


def _caps(request, user):
    ph = getattr(request.state, "phone", None)
    role = roles.role_of(auth.load_users().get(user))
    if ph and ph["ro"] and role:
        role = "viewer"
    return mobileapi.capabilities_for(role, bool(ph))


def _who(request):
    ph = getattr(request.state, "phone", None)
    return {"via": "phone" if ph else "browser", "phone": ph["id"] if ph else None, "request_id": request.state.request_id}


def _pending():
    try:
        import mobileapprovals as AP
        AP._sweep(int(__import__("time").time()))
        return [{"id": r[0], "action": r[1]} for r in AP.q("SELECT id, action FROM approvals WHERE state='pending' AND action IN ('reboot','poweroff') ORDER BY id")]
    except Exception:
        return []


@v1.get("/power")
def state(request: Request, user: str = Depends(current_user)):
    require(request, user, "view")
    import actions
    c = _caps(request, user)
    return reply(request, {"host": socket.gethostname(), "allowed": enabled(), "can_now": bool(c.get("power_now")),
                           "can_request": bool(c.get("approval_request")), "update_running": actions.update_running() or "",
                           "reboot_required": Path("/run/reboot-required").exists(), "pending": _pending()})


class PowerAsk(BaseModel):
    confirm: str = Field("", max_length=253)


@v1.post("/power/{action}")
def power_now(action: Literal["reboot", "poweroff"], body: PowerAsk, request: Request, user: str = Depends(current_user)):
    require(request, user, "power_now")
    ip = request.client.host

    def make():
        import actions
        host = socket.gethostname()
        if body.confirm.strip() != host:
            raise HTTPException(400, f"Type the server's name ({host}) to confirm.")
        try:
            actions.check_power(action)          # no update running, and the sudo rule is there: checked before answering
        except actions.ActionError as e:
            audit(user, ip, "power_refused", action=action, reason=e.message[:200], **_who(request))
            raise HTTPException(e.status, e.message)
        audit(user, ip, "power_action", action=action, host=host, **_who(request))

        def go():
            try:
                actions.run_power(action)
            except Exception as e:
                audit(user, "-", "power_failed", action=action, error=str(getattr(e, "message", e))[:200])
        threading.Timer(3.0, go).start()
        return 202, {"action": action, "host": host, "message": f"{host} is {WORDS[action]} now."}
    return idempotent(request, user, "power_" + action, {"action": action, "confirm": body.confirm.strip()}, make)
