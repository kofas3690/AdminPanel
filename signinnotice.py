"""Settings and test button for the sign-in notices (the notices themselves are sent by signin_hooks.py)."""
import socket
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from auth import current_user
from audit import audit
import chatalerts, mailer
import signin_hooks as hooks

router = APIRouter(prefix="/api/signinnotice")


class Body(BaseModel):
    enabled: bool = False
    mode: Literal["new", "all"] = "new"
    lockout: bool = True
    phone: bool = True               # 7.9.77: new sign-ins as events for the phone app, with Not me


def channels():
    out = []
    if mailer.get()["enabled"]:
        out.append("email")
    out += [n for n in chatalerts.enabled_channels() if chatalerts.ready(n)]
    return out


def view(user):
    return {**hooks.get(), "channels": channels(), "known_addresses": len(hooks.known.get(user) or []),
            "known_browsers": len(hooks.known_devices.get(user) or [])}


@router.get("")
def get_settings(user: str = Depends(current_user)):
    return view(user)


@router.put("")
def save(body: Body, request: Request, user: str = Depends(current_user)):
    cfg = {"enabled": body.enabled, "mode": body.mode, "lockout": body.lockout, "phone": body.phone}
    hooks.settings_store["cfg"] = cfg
    audit(user, request.client.host, "signin_notice_settings", **cfg)
    return view(user)


@router.post("/test")
def test(request: Request, user: str = Depends(current_user)):
    if not channels():
        raise HTTPException(400, "No alert channel is switched on yet. Set up email, Telegram or WhatsApp above first.")
    host = socket.gethostname()
    done = hooks.send_all(f"[{host}] AdminPanel sign-in notice test",
                          "This is a test of the sign-in notices from the AdminPanel on " + host + ".\nIf you can read it, real notices will reach you here.")
    audit(user, request.client.host, "signin_notice_test", sent_to=",".join(done) or "nothing")
    if not done:
        raise HTTPException(400, "Sending failed on every channel. See the audit log for the reason.")
    return {"ok": True, "sent_to": done}


class ForgetOne(BaseModel):
    kind: Literal["address", "browser"]
    value: str = Field(min_length=1, max_length=200)


@router.get("/known")
def known(request: Request, user: str = Depends(current_user)):
    """7.9.89: the addresses and browsers this account has signed in from, each with when first and last seen, and which
    one this is (the address and browser of this request)."""
    return {"user": user, **hooks.known_list(user),
            "here": {"address": request.client.host, "browser": hooks.device_of(request.headers.get("user-agent", ""))}}


@router.post("/known/forget")
def forget_one(body: ForgetOne, request: Request, user: str = Depends(current_user)):
    """7.9.89: forget one address or browser (a lost laptop, an old office). The next sign-in from it counts as new again,
    with a notice. It only makes the notices more watchful, so it needs no password."""
    if not hooks.forget_one(user, body.kind, body.value):
        raise HTTPException(404, f"That {body.kind} is not in this account's list.")
    audit(user, request.client.host, "signin_known_forgotten", kind=body.kind, value=hooks.clean(body.value, 64))
    return known(request, user)


@router.post("/forget")
def forget(request: Request, user: str = Depends(current_user)):
    """Forget the known addresses of the signed-in account; the next sign-in is learned again without a notice."""
    hooks.known.pop(user, None)
    hooks.known_devices.pop(user, None)          # 7.9.77: and its browsers
    audit(user, request.client.host, "signin_known_cleared")
    return view(user)
