"""7.9.77: "Not me" for a new sign-in, from the phone (contract section 51).

A sign-in from an address or a browser an account has not used before is a `signin_new` event (signin_hooks.py). Its
deep link carries the session's short id (the first 16 characters of its stored key, as on the web Security page; never
the session itself). POST /api/mobile/v1/signins/not-me {event} ends that session at once:
  - the account's own phones may do it for that account (also a look-only phone: it only takes access away);
  - an administrator on a full phone may do it for any account (capability `signin_end_any`).
Idempotency-Key required. Recorded in the audit log as `session_revoked` with the phone and why. The password is not
changed from a phone: the answer says to change it (and the recovery codes) on the web panel."""
import json
from fastapi import Depends, HTTPException, Request
from pydantic import BaseModel, Field
import auth, roles
from audit import audit
from auth import current_user
from mobileapi import router, idempotent, capabilities_for
import mobileevents as E


class NotMe(BaseModel):
    event: str = Field(pattern=r"^evt_[0-9]{1,12}$")


@router.post("/signins/not-me")
def not_me(body: NotMe, request: Request, user: str = Depends(current_user)):
    ph = getattr(request.state, "phone", None) or {}
    owner = E.who(request, user)
    vw, va = E.visible(owner)
    rows = E.q("SELECT e.tname, e.params FROM events e WHERE e.seq=? AND e.type='signin_new' AND " + vw, [E.seq_of(body.event)] + va)  # nosec B608: fixed pieces, values bound
    if not rows:
        raise HTTPException(404, "That sign-in is not in the list (it may be older than 30 days).")
    account, params = rows[0][0] or "", json.loads(rows[0][1] or "{}")
    sid = params.get("session") or ""
    role = roles.role_of(auth.load_users().get(user))
    if ph.get("ro") and role:
        role = "viewer"
    if account != user and not capabilities_for(role, bool(ph)).get("signin_end_any"):
        raise HTTPException(403, "Only that account, or an administrator on a full phone, can end this sign-in.")

    def make():
        hits = [k for k, v in auth.sessions.items() if sid and k.startswith(sid) and isinstance(v, list) and v and v[0] == account]
        for k in hits:
            auth.sessions.delete_raw(k)
        audit(user, request.client.host, "session_revoked", id=sid or "-", account=account, reason="not me", ended=len(hits),
              phone=ph.get("id", ""))
        return 200, {"ended": bool(hits), "account": account, "ip": str(params.get("ip") or "")[:64],
                     "next": "Change the password and the recovery codes of " + account + " on the web panel (Panel access), "
                             "and end any other session you do not know on the Security page."}
    return idempotent(request, user, "signin_not_me", body.model_dump(), make)


# ---- 7.9.89: known sign-in places and browsers (contract section 54) ----
class ForgetKnown(BaseModel):
    kind: str = Field(pattern=r"^(address|browser)$")
    value: str = Field(min_length=1, max_length=200)
    account: str | None = Field(default=None, max_length=64)    # 7.9.92: another account (administrators on a full phone)


def may_any(request, user):
    """7.9.92: an administrator on a full phone may open and forget for any account (capability signin_known_any)."""
    ph = getattr(request.state, "phone", None) or {}
    role = roles.role_of(auth.load_users().get(user))
    if ph.get("ro") and role:
        role = "viewer"
    return bool(capabilities_for(role, bool(ph)).get("signin_known_any"))


def whose_known(request, user, account):
    if not account or account == user:
        return user
    if not may_any(request, user):
        raise HTTPException(403, "Only an administrator on a full phone can look at another account's sign-ins.")
    if account not in auth.load_users():
        raise HTTPException(404, "There is no such account.")
    return account


def known_view(request, user, account=None):
    import signin_hooks
    acct = account or user
    out = {"user": acct, **signin_hooks.known_list(acct), "recent": signin_hooks.recent(acct, limit=30),   # 7.9.95: newest sign-ins
           "failed": signin_hooks.failed(acct, limit=20)}                                                 # 7.9.99: failed attempts
    if may_any(request, user):
        out["accounts"] = sorted(auth.load_users())
    return out


@router.get("/signins/known")
def known(request: Request, account: str | None = None, user: str = Depends(current_user)):
    """The addresses and browsers the phone's account has signed in to the web panel from, with first and last seen.
    7.9.92: ?account= another account's, for an administrator on a full phone (who also gets `accounts`)."""
    from mobileapi import reply
    return reply(request, known_view(request, user, whose_known(request, user, account)))


@router.post("/signins/known/forget")
def forget_known(body: ForgetKnown, request: Request, user: str = Depends(current_user)):
    """Forget one of them: the next sign-in from it counts as new again (a notice, and Not me). Any phone of the account,
    also a look-only one: it only makes the notices more watchful."""
    import signin_hooks
    ph = getattr(request.state, "phone", None) or {}
    acct = whose_known(request, user, body.account)

    def make():
        if not signin_hooks.forget_one(acct, body.kind, body.value):
            raise HTTPException(404, f"That {body.kind} is not in this account's list.")
        audit(user, request.client.host, "signin_known_forgotten", kind=body.kind, value=signin_hooks.clean(body.value, 64), phone=ph.get("id", ""),
              account=acct)
        return 200, known_view(request, user, acct)
    return idempotent(request, user, "signin_known_forget", body.model_dump(), make)


# ---- 7.9.97: end a session from the recent sign-ins (contract section 54) ----
class EndSession(BaseModel):
    id: str = Field(pattern=r"^[0-9a-f]{16}$")
    account: str | None = Field(default=None, max_length=64)


@router.post("/signins/end")
def end_session(body: EndSession, request: Request, user: str = Depends(current_user)):
    """End one still-signed-in web session of the account (from `recent`). One's own: any phone of the account, as Not me.
    Another account's: an administrator on a full phone (signin_known_any)."""
    import signin_hooks
    ph = getattr(request.state, "phone", None) or {}
    acct = whose_known(request, user, body.account)

    def make():
        if not signin_hooks.end_session(acct, body.id):
            raise HTTPException(404, "That session has already ended, or is not one of this account's.")
        audit(user, request.client.host, "session_revoked", id=body.id, account=acct, reason="from recent sign-ins", phone=ph.get("id", ""))
        return 200, known_view(request, user, acct)
    return idempotent(request, user, "signin_end_session", body.model_dump(), make)
