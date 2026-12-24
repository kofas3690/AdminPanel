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
    password_known: bool = True      # 7.9.101: tell at once when the right password comes with a wrong code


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
    cfg = {"enabled": body.enabled, "mode": body.mode, "lockout": body.lockout, "phone": body.phone, "password_known": body.password_known}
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
    account: str | None = Field(default=None, max_length=64)    # 7.9.92: another account (administrators)


def whose(user, account):
    """7.9.92: the account to look at: one's own, or (administrators only) any existing account."""
    if not account or account == user:
        return user
    import auth, paneladmin
    paneladmin.need_admin(user)
    if account not in auth.load_users():
        raise HTTPException(404, "There is no such account.")
    return account


def known_view(request, user, account):
    import auth
    mine = (auth.sessions.stored_key(request.cookies.get("session")) or "")[:16] if request.cookies.get("session") else ""
    out = {"user": account, **hooks.known_list(account), "here": None, "recent": hooks.recent(account, current_sid=mine),   # 7.9.95
           "failed": hooks.failed(account)}                                                                                  # 7.9.99
    if account == user:
        out["here"] = {"address": request.client.host, "browser": hooks.device_of(request.headers.get("user-agent", ""))}
    import auth, roles
    if roles.role_of(auth.load_users().get(user)) == "admin":     # 7.9.92: whose lists an administrator may open
        out["accounts"] = sorted(auth.load_users())
    return out


@router.get("/known")
def known(request: Request, account: str | None = None, user: str = Depends(current_user)):
    """7.9.89: the addresses and browsers this account has signed in from, each with when first and last seen, and which
    one this is (the address and browser of this request). 7.9.92: ?account= another account's, for administrators."""
    return known_view(request, user, whose(user, account))


@router.post("/known/forget")
def forget_one(body: ForgetOne, request: Request, user: str = Depends(current_user)):
    """7.9.89: forget one address or browser (a lost laptop, an old office). The next sign-in from it counts as new again,
    with a notice. It only makes the notices more watchful, so it needs no password. 7.9.92: an administrator may do it
    for another account (a person who lost their laptop)."""
    acct = whose(user, body.account)
    if not hooks.forget_one(acct, body.kind, body.value):
        raise HTTPException(404, f"That {body.kind} is not in this account's list.")
    audit(user, request.client.host, "signin_known_forgotten", kind=body.kind, value=hooks.clean(body.value, 64), account=acct)
    return known_view(request, user, acct)


class EndOne(BaseModel):
    id: str = Field(pattern=r"^[0-9a-f]{16}$")
    account: str | None = Field(default=None, max_length=64)


@router.post("/known/end")
def end_one(body: EndOne, request: Request, user: str = Depends(current_user)):
    """7.9.97: end a session that is still signed in, from Recent sign-ins: one's own, or (administrators) anyone's.
    Not the session asking (that is Log out)."""
    import auth
    acct = whose(user, body.account)
    mine = (auth.sessions.stored_key(request.cookies.get("session")) or "")[:16] if request.cookies.get("session") else ""
    if body.id == mine:
        raise HTTPException(400, "That is this session. Use Log out instead.")
    if not hooks.end_session(acct, body.id):
        raise HTTPException(404, "That session has already ended, or is not one of this account's.")
    audit(user, request.client.host, "session_revoked", id=body.id, account=acct, reason="from recent sign-ins")
    return known_view(request, user, acct)


@router.post("/forget")
def forget(request: Request, user: str = Depends(current_user)):
    """Forget the known addresses of the signed-in account; the next sign-in is learned again without a notice."""
    hooks.known.pop(user, None)
    hooks.known_devices.pop(user, None)          # 7.9.77: and its browsers
    audit(user, request.client.host, "signin_known_cleared")
    return view(user)
