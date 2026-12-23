"""7.9.93: the weekly report: one message a week on the alert channels (email, Telegram, WhatsApp, ntfy), with what moves
too slowly for an alert. It has the disk forecast (diskforecast.py), the biggest services and those that keep growing
(servicemem.py), the alerts open now, the last backup and whether a restart is waiting. Off until an administrator
switches it on (Alerts page, Weekly report). It is sent on the chosen day and hour (server time), at most once in 6 days,
and Send now sends it at once. Each part is put together on its own, so a part that cannot be read says so and the rest
still goes. Nothing secret goes in it: no addresses, keys or passwords."""
import socket, threading, time
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from audit import audit
from auth import current_user
from store import PersistentDict

router = APIRouter(prefix="/api/weeklyreport")
store = PersistentDict("weekly_report")
DEFAULTS = {"enabled": False, "day": 0, "hour": 8}          # Monday, 08:00 server time
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
GAP = 6 * 86400                                              # never twice in 6 days
CHECK_EVERY = 600


def get():
    s = dict(DEFAULTS)
    s.update(store.get("cfg") or {})
    return s


def size(b):
    b = abs(int(b or 0))
    return f"{b / 1024 ** 3:.1f} GB" if b >= 0.95 * 1024 ** 3 else f"{b / 1024 ** 2:.0f} MB"


def _part(title, fn):
    try:
        lines = fn()
    except Exception:
        lines = ["Could not be read this time."]
    return title + "\n" + "\n".join("  " + x for x in lines)


def _disk():
    import diskforecast
    f = diskforecast.forecast()
    out = []
    if f.get("percent") is not None:
        out.append(f"{f['percent']:.0f}% full, of {size(f['total'])}.")
    out.append(f["text"])
    return out


def _services():
    import servicemem
    cur = servicemem.current()
    if not cur:
        return ["No service holds 32 MB or more (or the panel has just started reading them)."]
    out = [f"{s['unit']}: {size(s['bytes'])} ({s['share'] * 100:.0f}%)" + (", keeps growing" if s["growing"] else "") for s in cur[:5]]
    grow = [s for s in cur if s["growing"]]
    if grow:
        out.append("Growing like a leak: " + ", ".join(s["unit"] for s in grow[:5]) + ". Restarting it frees the memory.")
    return out


def _alerts():
    import alerts
    act = [a for a in alerts.scan()[1] if not a.get("muted")]
    if not act:
        return ["None open."]
    crit = sum(a["severity"] == "critical" for a in act)
    out = [f"{len(act)} open ({crit} critical)."]
    out += [f"- {a['title']}" for a in act[:6]]
    return out


def _backup():
    import backupcheck
    b = backupcheck.brief()
    if not b:
        return ["No backup information."]
    last = b.get("last") if isinstance(b.get("last"), dict) else None
    if not last:
        return ["No backup has run yet."]
    when = time.strftime("%a %d %b %H:%M", time.localtime(last.get("t") or 0))
    return [f"Last backup {when}: " + ("succeeded." if last.get("ok") else "FAILED: " + str(last.get("error") or "")[:150])]


def _restart():
    import reboot
    r = reboot.info()
    if not r.get("required"):
        return ["No restart waiting."]
    pk = ", ".join((r.get("packages") or [])[:5])
    return ["A restart is waiting" + (f" (for {pk})" if pk else "") + "."]


def compose(now=None):
    """(subject, text) of the report."""
    host = socket.gethostname()
    day = time.strftime("%d %b %Y", time.localtime(now or time.time()))
    parts = [
        f"Weekly report for {host}, {day}.",
        _part("Disk", _disk),
        _part("Services by memory", _services),
        _part("Alerts", _alerts),
        _part("Backups", _backup),
        _part("Restart", _restart),
        "Sent by the AdminPanel once a week. Switch it off on the Alerts page, Weekly report.",
    ]
    return f"[{host}] AdminPanel weekly report", "\n\n".join(parts)


def send(who="system", ip="-"):
    import signin_hooks
    subject, text = compose()
    done = signin_hooks.send_all(subject, text)
    if done:
        store["last"] = int(time.time())
    audit(who, ip, "weekly_report_sent", sent_to=",".join(done) or "nothing")
    return done


def due(cfg, now, last):
    """Sent at the chosen day and hour (server time), at most once in 6 days."""
    if not cfg["enabled"]:
        return False
    t = time.localtime(now)
    return t.tm_wday == cfg["day"] and t.tm_hour == cfg["hour"] and now - (last or 0) >= GAP


def _loop():
    time.sleep(120)
    while True:
        try:
            if due(get(), time.time(), store.get("last")):
                send()
        except Exception:
            pass
        time.sleep(CHECK_EVERY)


def start():
    threading.Thread(target=_loop, name="weekly-report", daemon=True).start()


def channels():
    import signinnotice
    return signinnotice.channels()


def view():
    return {**get(), "channels": channels(), "last": store.get("last"), "days": DAYS}


class Body(BaseModel):
    enabled: bool = False
    day: int = Field(0, ge=0, le=6)
    hour: int = Field(8, ge=0, le=23)


@router.get("")
def settings(user: str = Depends(current_user)):
    return view()


@router.get("/preview")
def preview(user: str = Depends(current_user)):
    subject, text = compose()
    return {"subject": subject, "text": text}


@router.put("")
def save(body: Body, request: Request, user: str = Depends(current_user)):
    store["cfg"] = body.model_dump()
    audit(user, request.client.host, "weekly_report_settings", **body.model_dump())
    return view()


@router.post("/send")
def send_now(request: Request, user: str = Depends(current_user)):
    if not channels():
        raise HTTPException(400, "No alert channel is switched on yet. Set up email, Telegram, WhatsApp or ntfy above first.")
    done = send(user, request.client.host)
    if not done:
        raise HTTPException(400, "Sending failed on every channel. See the audit log for the reason.")
    return {"ok": True, "sent_to": done}

