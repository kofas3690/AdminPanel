"""Scheduled updates of the servers, on the phone (6.64.0): GET and PUT /api/mobile/v1/fleet-schedule
(contract section 33).

The schedule itself lives on this server's Servers page (remote.py, 6.63.0): at a day and time, the servers that are
behind, on the remote list and allowed are updated one after another. Here a phone can see it (anyone who may view):
on or off, the day and time, the next run, the last result and whether an update of several servers runs right now.
An administrator on a full phone (capability `fleet_schedule`) can switch it on or off and change the day and time;
Idempotency-Key required, as for every change from a phone. The audit log records the change with the phone."""
import time
from fastapi import Depends, HTTPException, Request
from pydantic import BaseModel
from audit import audit
from auth import current_user
from mobileapi import router, reply, require, idempotent
import remote


def view():
    v = remote._schedule_view()
    last = v.get("last") if isinstance(v.get("last"), dict) else None
    with remote._jobs_lock:
        b = dict(remote._batch)
    return {
        "enabled": v["enabled"], "day": v["day"], "time": v["time"], "tz": v.get("tz", ""),
        "next": v.get("next"), "days": v.get("days", {}),
        "last": {"at": last.get("at"), "note": str(last.get("note", ""))[:600], "count": last.get("count", 0)} if last else None,
        "machines": sum(1 for _ in remote.hosts.items()), # servers on the remote list; with none, a schedule does nothing
        "batch": {"state": b.get("state", "none"), "at": b.get("at", 0), "names": list(b.get("names") or [])[:50],
                  "note": str(b.get("note", ""))[:600], "scheduled": bool(b.get("scheduled"))},
    }


@router.get("/fleet-schedule")
def get_schedule(request: Request, user: str = Depends(current_user)):
    require(request, user, "view")
    return reply(request, view())


class Body(BaseModel):
    enabled: bool
    day: str
    time: str


@router.put("/fleet-schedule")
def set_schedule(body: Body, request: Request, user: str = Depends(current_user)):
    require(request, user, "fleet_schedule")
    if body.day not in remote.DAY_NAMES:
        raise HTTPException(400, "Pick every day or a day of the week")
    if not remote.TIME_RE.match(body.time.strip()):
        raise HTTPException(400, "Give the time as HH:MM, 24-hour, for example 03:00")
    ph = getattr(request.state, "phone", None) or {}

    def make():
        remote.schedule["cfg"] = {"enabled": bool(body.enabled), "day": body.day, "time": body.time.strip()}
        if body.enabled:                                   # as on the web page: an open slot does not start at once
            lt = time.localtime()
            start = remote._slot_start(remote._sched(), lt)
            if start is not None and start <= time.time() < start + remote.WINDOW:
                remote.schedule["slot"] = time.strftime("%Y-%m-%d ", lt) + remote._sched()["time"]
        audit(user, request.client.host, "remote_updates_schedule", enabled=bool(body.enabled), day=body.day,
              time=body.time.strip(), phone=ph.get("id", ""))
        return 200, view()
    return idempotent(request, user, "fleet_schedule", body.model_dump(), make)
