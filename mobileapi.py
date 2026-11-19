"""Mobile API v1: the stable, versioned contract the AdminPanel Mobile app builds on.

Everything under /api/mobile/v1 follows the same rules (full text in docs/mobile-api-v1.md):
  * every reply is an envelope: {"ok": true, "data": ..., "request_id": ..., "server_time": {...}}
    or {"ok": false, "error": {"code": ..., "message": ...}, "request_id": ..., "server_time": {...}}
  * every reply carries an X-Request-ID header (the caller's own if it sent a sane one) that also goes in the audit log
  * the app asks GET /api/mobile/v1/capabilities first and shows only what that says the phone may do
  * capabilities are worked out by asking roles.decide(), the same function that enforces permissions, so the
    list can never say "yes" where the panel would say "no"
Later features (notifications, history, backups, audit) add endpoints here and turn their "features" flag on."""
import re, time, uuid
from pathlib import Path
from fastapi import APIRouter, Depends, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute
from fastapi import HTTPException
import auth, roles
from auth import current_user

API_VERSION = 1
MIN_API_VERSION = 1
MIN_APP_VERSION = "0.6.0"
RID_RE = re.compile(r"^[A-Za-z0-9._-]{8,64}$")
CODES = {400: "bad_request", 401: "unauthorized", 403: "forbidden", 404: "not_found", 405: "method_not_allowed", 409: "conflict",
         413: "too_large", 422: "invalid_request", 429: "rate_limited"}


def server_version():
    try:
        return (Path(__file__).parent / "VERSION").read_text().strip()[:40] or "unknown"
    except OSError:
        return "unknown"


def server_time():
    now = time.time()
    return {"epoch": int(now), "iso": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now))}


def new_request_id(supplied=None):
    return supplied if supplied and RID_RE.fullmatch(supplied) else uuid.uuid4().hex


def error_body(status, message, rid):
    return {"ok": False, "error": {"code": CODES.get(status, "server_error" if status >= 500 else "error"), "message": str(message)[:500]},
            "request_id": rid, "server_time": server_time()}


def reply(request, data):
    return {"ok": True, "data": data, "request_id": request.state.request_id, "server_time": server_time()}


class V1Route(APIRoute):
    """Gives every v1 endpoint the request ID, the no-store header and the error envelope."""

    def get_route_handler(self):
        inner = super().get_route_handler()

        async def handler(request):
            rid = new_request_id(request.headers.get("x-request-id"))
            request.state.request_id = rid
            try:
                resp = await inner(request)
            except HTTPException as e:
                resp = JSONResponse(error_body(e.status_code, e.detail, rid), status_code=e.status_code, headers=e.headers)
            except RequestValidationError as e:
                first = (e.errors() or [{}])[0]
                resp = JSONResponse(error_body(422, f'{".".join(str(x) for x in first.get("loc", [])[1:])}: {first.get("msg", "invalid")}', rid), status_code=422)
            resp.headers["X-Request-ID"] = rid
            resp.headers["Cache-Control"] = "no-store"
            return resp
        return handler


router = APIRouter(prefix="/api/mobile/v1", route_class=V1Route)

# What each capability means, as a request the roles module can judge. Never hand-written yes/no.
PROBES = {
    "service_actions": ("POST", "/api/units/action"),
    "updates_run": ("POST", "/api/updates/run/upgrade"),
    "restart_schedule": ("POST", "/api/schedule/set"),
    "backup_run": ("POST", "/api/backup/start"),
    "reboot_now": ("POST", "/api/power/reboot"),
    "audit_view": ("GET", "/api/auditlog"),
}
# Features the server can serve. Each later release flips its own flag when its endpoints exist.
FEATURES = {"notifications": True, "metrics_history": False, "backups": False, "audit": False, "maintenance": False, "server_status": False}
LIMITS = {"page_default": 50, "page_max": 100, "idempotency_ttl_seconds": 86400}


def capabilities_for(role, phone):
    out = {"view": role in roles.ROLES}
    for name, (method, path) in PROBES.items():
        out[name] = role in roles.ROLES and roles.decide(role, method, path, phone=phone) is None
    out["notifications"] = out["view"]
    return out


def require(request, user, capability):
    """For later endpoints: refuse unless the caller has this capability. Server-side, so hiding buttons is never the only guard."""
    from fastapi import HTTPException
    ph = getattr(request.state, "phone", None)
    role = roles.role_of(auth.load_users().get(user))
    if ph and ph["ro"] and role:
        role = "viewer"
    if not capabilities_for(role, bool(ph)).get(capability):
        raise HTTPException(403, "Your role cannot do this from the phone app.")
    return role


@router.get("/capabilities")
def capabilities(request: Request, user: str = Depends(current_user)):
    ph = getattr(request.state, "phone", None)
    declared = roles.role_of(auth.load_users().get(user))
    effective = "viewer" if (ph and ph["ro"] and declared) else declared
    return reply(request, {
        "api_version": API_VERSION, "min_api_version": MIN_API_VERSION, "server_version": server_version(), "min_app_version": MIN_APP_VERSION,
        "identity": {"user": user, "role": declared, "effective_role": effective, "via": "phone" if ph else "browser",
                     "phone": {"id": ph["id"], "read_only": ph["ro"]} if ph else None},
        "capabilities": capabilities_for(effective, bool(ph)),
        "features": FEATURES, "limits": LIMITS,
    })
