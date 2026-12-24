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
# 7.9.96: which parts it has, chosen on the Alerts page (and the phone); all of them to start with
PARTS = {"disk": "Disk", "services": "Services by memory", "alerts": "Alerts", "backups": "Backups", "restart": "Restart",
         "updates": "Updates", "signins": "Sign-ins"}
DEFAULTS = {"enabled": False, "day": 0, "hour": 8, "parts": list(PARTS)}   # Monday, 08:00 server time
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
GAP = 6 * 86400                                              # never twice in 6 days
CHECK_EVERY = 600


def get():
    s = dict(DEFAULTS)
    s.update(store.get("cfg") or {})
    p = s.get("parts")
    s["parts"] = [x for x in PARTS if x in p] if isinstance(p, list) else list(PARTS)    # older settings: every part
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


def _updates():
    """7.9.96: pending updates, and how many fix security problems."""
    import updates
    pk, age, err = updates.upgradable()
    if err and not pk:
        return ["Could not be read: " + err[:120]]
    if not pk:
        return ["Everything is up to date."]
    sec = [p["name"] for p in pk if p.get("security")]
    out = [f"{len(pk)} waiting" + (f", {len(sec)} of them security fixes" if sec else "") + "."]
    if sec:
        out.append("Security: " + ", ".join(sorted(sec)[:8]) + (" and more" if len(sec) > 8 else "") + ".")
    if age is not None and age > 3 * 86400:
        out.append(f"The package list was last refreshed {age // 86400} days ago.")
    return out


def _signins(now=None):
    """7.9.96: the last 7 days' sign-ins to the web panel, per account, and the unusual ones (new address or browser,
    recovery code). Account names and counts only, no addresses: the report may go to a chat."""
    import auth, signin_hooks
    now = now or time.time()
    rows = []
    for user in sorted(auth.load_users()):
        week = [r for r in signin_hooks.recent(user, limit=200) if r["t"] >= now - 7 * 86400]
        bad = [r for r in signin_hooks.failed(user, limit=300) if r["last"] >= now - 7 * 86400]      # 7.9.99
        nbad, ncode = sum(r["count"] for r in bad), sum(r["count"] for r in bad if r["kind"] == "code")
        if week or bad:
            odd = [r for r in week if not r["first"] and (r["new_address"] or r["new_browser"] or r["recovery"])]
            rows.append(f"{user}: {len(week)}" + (f", {len(odd)} from a new address or browser, or with a recovery code" if odd else "") +
                        (f"; {nbad} failed attempt{'s' if nbad != 1 else ''}" if nbad else "") +
                        (f", {ncode} with the right password (change it)" if ncode else ""))
    return rows or ["No sign-ins this week."]


SECTIONS = {"disk": _disk, "services": _services, "alerts": _alerts, "backups": _backup, "restart": _restart,
            "updates": _updates, "signins": _signins}


def compose(now=None, parts=None):
    """(subject, text) of the report, with the chosen parts (7.9.96: the settings' parts when none are given)."""
    host = socket.gethostname()
    day = time.strftime("%d %b %Y", time.localtime(now or time.time()))
    chosen = get()["parts"] if parts is None else [p for p in PARTS if p in parts]
    body = [f"Weekly report for {host}, {day}."]
    body += [_part(PARTS[p], SECTIONS[p]) for p in chosen]
    if not chosen:
        body.append("No parts are chosen. Choose them on the Alerts page, Weekly report.")
    body.append("Sent by the AdminPanel once a week. Switch it off on the Alerts page, Weekly report.")
    return f"[{host}] AdminPanel weekly report", "\n\n".join(body)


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
    return {**get(), "channels": channels(), "last": store.get("last"), "days": DAYS, "part_names": PARTS}


class Body(BaseModel):
    enabled: bool = False
    day: int = Field(0, ge=0, le=6)
    hour: int = Field(8, ge=0, le=23)
    parts: list[str] | None = Field(None, max_length=len(PARTS))   # 7.9.96: None keeps the chosen parts


def settle(body):
    """The settings to keep: an unknown part is refused; parts left out keep what was chosen."""
    d = body.model_dump()
    if d["parts"] is None:
        d["parts"] = get()["parts"]
    bad = [p for p in d["parts"] if p not in PARTS]
    if bad:
        raise HTTPException(422, "Unknown part: " + ", ".join(bad[:3]) + ". The parts are: " + ", ".join(PARTS) + ".")
    d["parts"] = [p for p in PARTS if p in d["parts"]]
    return d


@router.get("")
def settings(user: str = Depends(current_user)):
    return view()


@router.get("/preview")
def preview(parts: str | None = None, user: str = Depends(current_user)):
    """What it would say; ?parts=disk,alerts shows a choice before it is saved (7.9.96)."""
    subject, text = compose(parts=None if parts is None else [p for p in parts.split(",") if p])
    return {"subject": subject, "text": text}


@router.put("")
def save(body: Body, request: Request, user: str = Depends(current_user)):
    d = settle(body)
    store["cfg"] = d
    audit(user, request.client.host, "weekly_report_settings", enabled=d["enabled"], day=d["day"], hour=d["hour"], parts=",".join(d["parts"]))
    return view()


@router.post("/send")
def send_now(request: Request, user: str = Depends(current_user)):
    if not channels():
        raise HTTPException(400, "No alert channel is switched on yet. Set up email, Telegram, WhatsApp or ntfy above first.")
    done = send(user, request.client.host)
    if not done:
        raise HTTPException(400, "Sending failed on every channel. See the audit log for the reason.")
    return {"ok": True, "sent_to": done}

