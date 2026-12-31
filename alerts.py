"""Warnings for the administrator: a disk that is filling up, memory running out, failed services.

Nothing here changes the machine. Each request looks at the machine as it is now and returns the
problems it finds, so the list is always current and there is no separate alert history to go stale.
The only stored thing is the settings (thresholds and the services the person chose to mute).
"""
import json, socket, threading, time
import psutil
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from auth import current_user
from audit import audit
from store import PersistentDict
import units
import mailer
import fsusage
import chatalerts
import smart
import certs
import reboot
import backupcheck

router = APIRouter(prefix="/api/alerts")
store = PersistentDict("alert_settings")

DEFAULTS = {"disk_warn": 85, "disk_crit": 95, "mem_warn": 90, "muted": []}
ORDER = {"critical": 0, "warning": 1}


def settings():
    s = dict(DEFAULTS)
    s.update(store.get("cfg") or {})
    return s


def disk_alerts(cfg):
    out, seen = [], set()
    for m in sorted(fsusage.mounts(), key=lambda m: (len(m["mount"]), m["mount"])):
        if m["device"] in seen or m["mount"].startswith("/boot/efi"):
            continue                            # a disk mounted in several places is reported once
        seen.add(m["device"])
        status, u = fsusage.stat(m["mount"])
        if status == "stuck":
            out.append({"id": "stuck:" + m["mount"], "severity": "critical", "kind": "disk",
                        "title": f"{m['mount']} is not answering",
                        "detail": f"The disk {m['device']} did not respond. It may be disconnected or failing.",
                        "link": "/storage.html"})
            continue
        if status != "ok":
            continue
        if u["inodes_total"]:                   # a disk can be full of tiny files long before its space is used
            ip = (u["inodes_total"] - u["inodes_free"]) / u["inodes_total"] * 100
            isev = "critical" if ip >= INODE_CRIT else "warning" if ip >= INODE_WARN else None
            if isev:
                out.append({"id": "inodes:" + m["mount"], "severity": isev, "kind": "disk",
                            "title": f"{m['mount']} is out of file slots ({ip:.0f}% of inodes used)",
                            "detail": f"Only {u['inodes_free']:,} more files can be created on {m['device']}, even though space may remain. Look for a folder with millions of small files (sessions, mail queue, caches).",
                            "link": "/usage.html"})
        sev = "critical" if u["percent"] >= cfg["disk_crit"] else "warning" if u["percent"] >= cfg["disk_warn"] else None
        low = None
        if u["total"] >= LOW_FREE_MIN_DISK:      # 7.9.81: too little room left, whatever the percentage says
            low = "critical" if u["free"] < LOW_FREE_CRIT else "warning" if u["free"] < LOW_FREE_WARN else None
        worst = "critical" if "critical" in (sev, low) else "warning" if "warning" in (sev, low) else None
        if worst:
            free = f"{u['free'] / 1e9:.1f} GB" if u["free"] >= 1e9 else f"{u['free'] / 1e6:.0f} MB"
            out.append({"id": "disk:" + m["mount"], "severity": worst, "kind": "disk",
                        "title": f"{m['mount']} is {u['percent']:.0f}% full" if sev else f"{m['mount']} has only {free} free",
                        "detail": f"{free} free of {u['total'] / 1e9:.1f} GB on {m['device']}."
                                  + (" Backups and updates stop below 500 MB." if u["free"] < LOW_FREE_CRIT else "")
                                  + (" See what can go on Free up space." if m["mount"] == "/" else ""),
                        "link": "/freespace.html" if m["mount"] == "/" else "/storage.html"})
    return out


def fill_rate(points):
    """7.9.81: (percent now, percentage points per second) from the main disk's samples [(t, percent)], by a straight
    line through them; None when there are too few, they span under 12 hours, or it is not growing by 2 points."""
    pts = [(t, d) for t, d in points if d is not None]
    if len(pts) < 6 or pts[-1][0] - pts[0][0] < FILL_MIN_SPAN:
        return None
    n = len(pts)
    mt, md = sum(t for t, _ in pts) / n, sum(d for _, d in pts) / n
    var = sum((t - mt) ** 2 for t, _ in pts)
    if var <= 0:
        return None
    slope = sum((t - mt) * (d - md) for t, d in pts) / var
    rise = slope * (pts[-1][0] - pts[0][0])
    if slope <= 0 or rise < FILL_MIN_RISE:
        return None
    return pts[-1][1], slope


def words_for(seconds):
    h = seconds / 3600
    return f"{max(1, round(h))} hour{'s' if round(h) != 1 else ''}" if h < 36 else f"{round(h / 24)} days"


def fill_alerts(cfg, now=None):
    """7.9.81: the main disk is filling up fast enough to be full within 3 days."""
    import metrics
    now = int(now or time.time())
    try:
        _step, pts = metrics.series_between(now - 86400, now)
        total = psutil.disk_usage("/").total
    except Exception:
        return []
    fr = fill_rate([(p["t"], p["disk"]) for p in pts])
    if not fr:
        return []
    pct, slope = fr
    eta = (100 - pct) / slope
    if eta > FILL_DAYS * 86400:
        return []
    per_day = slope * 86400 / 100 * total
    return [{"id": "diskfill:/", "severity": "critical" if eta < FILL_CRIT_H * 3600 else "warning", "kind": "disk",
             "title": f"/ is filling up: full in about {words_for(eta)}",
             "detail": f"It is {pct:.0f}% full and growing by about {per_day / 1e9:.1f} GB a day. Look at what is growing on Disk usage, "
                       "or free space on Free up space.",
             "link": "/usage.html"}]


def memory_alerts(cfg):
    m = psutil.virtual_memory()
    if m.percent < cfg["mem_warn"]:
        return []
    return [{"id": "memory", "severity": "warning", "kind": "memory",
             "title": f"Memory is {m.percent:.0f}% used",
             "detail": f"{m.available / 1e6:.0f} MB available of {m.total / 1e6:.0f} MB.",
             "link": "/units.html"}]


def failed_alerts(cfg):
    try:
        r = units.sc("--failed", "--no-pager", "--plain", "--output=json")
        rows = json.loads(r.stdout or "[]") if r.returncode == 0 else []
    except (HTTPException, ValueError):
        rows = []
    out = []
    try:
        import containerhealth                        # 7.9.29: a failed run of a container on a schedule is its own alert
        jobs = containerhealth.job_units()
    except Exception:
        jobs = set()
    for u in rows:
        name = u.get("unit") or ""
        if not units.UNIT_RE.fullmatch(name) or name in jobs:
            continue
        out.append({"id": "unit:" + name, "severity": "critical" if name.endswith(".service") else "warning",
                    "kind": "unit", "unit": name, "muted": name in cfg["muted"],
                    "title": f"{name} has failed",
                    "detail": (u.get("description") or "") + (" (" + u["sub"] + ")" if u.get("sub") else ""),
                    "link": "/units.html"})
    return out


def smart_alerts(cfg):
    """Disks whose own health report says they are failing or showing warning signs (from the hourly reading)."""
    d = smart.cached() or {}
    out = []
    for x in d.get("disks", []):
        if x.get("status") not in ("failing", "warning"):
            continue
        bad = x["status"] == "failing"
        out.append({"id": "smart:" + x["device"], "severity": "critical" if bad else "warning", "kind": "disk-health",
                    "title": f"Disk {x['device']} " + ("is failing" if bad else "shows warning signs"),
                    "detail": " ".join(x.get("reasons", []))[:300] + (" Back up its data now." if bad else ""),
                    "link": "/storage.html#health"})
    return out


def cert_alerts(cfg):
    """Certificates that have expired or will soon (from the hourly reading)."""
    d = certs.cached() or {}
    now = int(time.time())
    out = []
    for c in certs.annotate(d, now):
        if c["status"] == "ok":
            continue
        name = (c.get("names") or [c.get("subject", "certificate")])[0]
        if name.startswith("CN="):
            name = name[3:].split(",")[0]
        if c["status"] == "expired":
            title, detail = f"Certificate for {name} has expired", "Visitors and other machines will see certificate errors."
        else:
            n = c["days_left"]
            title = f"Certificate for {name} expires " + ("today" if n < 1 else f"in {n} day" + ("" if n == 1 else "s"))
            detail = "Renew it before then."
        out.append({"id": "cert:" + c["fp"][:16], "severity": "warning" if c["status"] == "warning" else "critical",
                    "kind": "certificate", "title": title, "detail": detail + " File: " + c["path"], "link": "/certs.html"})
    return out


def backup_alerts(cfg):
    """A backup that failed, or that has stopped running (see backupcheck.py)."""
    return backupcheck.evaluate(backupcheck.brief())


INODE_WARN, INODE_CRIT = 90, 97
# 7.9.81: a disk can be short of room while its percentage still looks fine (a small disk at 84%). On disks of 8 GB or more,
# less than 1 GB free is a warning, and less than 500 MB critical: backups and updates stop below that.
LOW_FREE_WARN, LOW_FREE_CRIT, LOW_FREE_MIN_DISK = 10 ** 9, 500 * 1024 ** 2, 8 * 10 ** 9    # critical: the backup helper's own limit
# 7.9.81: the main disk filling up: from the last day's samples (metrics.py), when it grew by at least 2 points and would
# be full within 3 days at that rate (critical within 12 hours). It needs 12 hours of samples first.
FILL_DAYS, FILL_CRIT_H, FILL_MIN_RISE, FILL_MIN_SPAN = 3, 12, 2.0, 12 * 3600


def reboot_alerts(cfg):
    """A reboot that has been waiting for more than a week (the pending update is not fully in effect until then)."""
    d = reboot.info()
    if not d["required"] or d["days"] is None or d["days"] < reboot.OVERDUE_DAYS:
        return []
    pk = (" Because of: " + ", ".join(d["packages"][:5]) + ".") if d["packages"] else ""
    return [{"id": "reboot-required", "severity": "warning", "kind": "reboot",
             "title": f"A reboot has been waiting for {d['days']} days",
             "detail": "Updates are installed but not fully in effect until the machine restarts." + pk,
             "link": "/updates.html"}]


def clock_alerts(cfg):
    """6.65.0: the clock is off, far from the hardware clock, or not synchronized for 30 minutes (clockhealth.py)."""
    try:
        import clockhealth
        h = clockhealth.info()
    except Exception:
        return []
    if not h.get("problem"):
        return []
    return [{"id": "clock-" + h["problem"], "severity": "warning", "kind": "clock", "title": h["title"], "detail": h["hint"], "link": "/clock.html"}]


def fleet_clock_alerts(cfg):
    """6.67.0: a server on the Servers page whose clock is more than 2 minutes from this one's (fleet.py)."""
    try:
        import fleet
        return fleet.clock_alerts(cfg)
    except Exception:
        return []


def vpn_alerts(cfg):
    """The Quick VPN is not running, not protected, or lost a server (see vpnhealth.py). Never breaks the other alerts."""
    try:
        import vpnhealth
        return vpnhealth.alerts()
    except Exception:
        return []


def image_update_alerts(cfg):
    """6.80.0: a container whose image has a newer version (imageupdates.py, checked once a day)."""
    try:
        import imageupdates
        return imageupdates.alerts()
    except Exception:
        return []


def container_alerts(cfg):
    """6.84.0: unhealthy, restarting, out of memory, stopped with an error, high CPU or memory (containerhealth.py)."""
    try:
        import containerhealth
        return containerhealth.alerts()
    except Exception:
        return []


def auto_update_alerts(cfg):
    """6.88.0: an automatic update that was rolled back (autoupdate.py), while it is held."""
    try:
        import autoupdate
        return autoupdate.alerts()
    except Exception:
        return []


def deploy_alerts(cfg):
    """7.9.127: a deploy on push whose last run failed, or that can't reach its remote (deploys.py)."""
    try:
        import deploys
        return deploys.alerts()
    except Exception:
        return []


def container_backup_alerts(cfg):
    """6.94.0: a chosen container or stack whose scheduled backup failed (cbackups.py), until its next backup works."""
    try:
        import cbackups
        return cbackups.alerts()
    except Exception:
        return []


def offsite_alerts(cfg):
    """6.99.0: the copy to another server failed, or no good copy for two days (offsite.py)."""
    try:
        import offsite
        return offsite.alerts()
    except Exception:
        return []


def approval_alerts(cfg):
    """7.9.22: a request from a phone waits for a second administrator, who may not have the phone app open; the alert
    reaches them by email or chat too, while the request is still valid (10 minutes)."""
    try:
        import mobileapprovals
        return mobileapprovals.alerts()
    except Exception:
        return []


def hang_alerts(cfg):
    """7.9.48: the last boot ended without shutting down (a freeze, a crash, a power cut), within a week (hangguard.py)."""
    try:
        import hangguard
        return hangguard.alerts()
    except Exception:
        return []


def uptime_alerts(cfg):
    """7.9.41: an uptime monitor that is down, or whose certificate expires soon (uptime.py)."""
    try:
        import uptime
        return uptime.alerts()
    except Exception:
        return []


def service_memory_alerts(cfg):
    """7.9.87: one service holds a large share of the memory, or keeps growing (servicemem.py)."""
    try:
        import servicemem
        return servicemem.alerts(cfg["muted"])
    except Exception:
        return []


def scan():
    cfg = settings()
    found = disk_alerts(cfg) + fill_alerts(cfg) + memory_alerts(cfg) + service_memory_alerts(cfg) + failed_alerts(cfg) + smart_alerts(cfg) + cert_alerts(cfg) + reboot_alerts(cfg) + backup_alerts(cfg) + vpn_alerts(cfg) + clock_alerts(cfg) + fleet_clock_alerts(cfg) + image_update_alerts(cfg) + container_alerts(cfg) + auto_update_alerts(cfg) + container_backup_alerts(cfg) + offsite_alerts(cfg) + approval_alerts(cfg) + uptime_alerts(cfg) + hang_alerts(cfg) + deploy_alerts(cfg)
    active = [a for a in found if not a.get("muted")]
    active.sort(key=lambda a: (ORDER[a["severity"]], a["title"]))
    return cfg, active, [a for a in found if a.get("muted")]


@router.get("")
def current(user: str = Depends(current_user)):
    cfg, active, muted = scan()
    try:
        import mobilemaint
        mw = mobilemaint.overview_data()["active"]       # 7.9.52: the top bar's Maintenance chip
    except Exception:
        mw = None
    return {"alerts": active, "muted_active": muted, "settings": cfg, "maintenance": mw,
            "critical": sum(a["severity"] == "critical" for a in active),
            "warning": sum(a["severity"] == "warning" for a in active)}


class Body(BaseModel):
    disk_warn: int
    disk_crit: int
    mem_warn: int
    muted: List[str] = []


@router.put("/settings")
def save(body: Body, request: Request, user: str = Depends(current_user)):
    if not (50 <= body.disk_warn <= 99) or not (51 <= body.disk_crit <= 100) or body.disk_warn >= body.disk_crit:
        raise HTTPException(400, "Disk: warning must be 50 to 99 and lower than critical (up to 100)")
    if not (50 <= body.mem_warn <= 100):
        raise HTTPException(400, "Memory warning must be between 50 and 100")
    muted = sorted({u for u in body.muted if units.UNIT_RE.fullmatch(u)})
    if len(muted) != len(set(body.muted)) or len(muted) > 100:
        raise HTTPException(400, "Invalid service name in the muted list")
    cfg = {"disk_warn": body.disk_warn, "disk_crit": body.disk_crit, "mem_warn": body.mem_warn, "muted": muted}
    store["cfg"] = cfg
    audit(user, request.client.host, "alert_settings", **{k: v for k, v in cfg.items() if k != "muted"}, muted=len(muted))
    return cfg


# ---- email -------------------------------------------------------------------------------------

notified = PersistentDict("alert_notified")     # "id|severity" -> time first mailed
CHECK_EVERY = 120                               # seconds between checks while email is on


class MailBody(BaseModel):
    enabled: bool
    host: str = ""
    port: int = 587
    security: str = "starttls"
    username: str = ""
    sender: str = ""
    to: List[str] = []
    password: Optional[str] = None              # empty or missing keeps the saved password


def mail_view():
    c = mailer.get()
    return {**c, "has_password": mailer.has_password()}


@router.get("/email")
def mail_get(user: str = Depends(current_user)):
    return mail_view()


@router.put("/email")
def mail_save(body: MailBody, request: Request, user: str = Depends(current_user)):
    c = {"enabled": body.enabled, "host": body.host.strip(), "port": body.port, "security": body.security,
         "username": body.username.strip(), "sender": body.sender.strip(),
         "to": [a.strip() for a in body.to if a.strip()]}
    pw = body.password or None
    try:
        mailer.validate(c, pw)
    except mailer.MailError as e:
        raise HTTPException(400, str(e))
    if pw is not None:
        mailer.set_password(pw)
    if not c["enabled"] or c["host"] != mailer.get()["host"]:
        for k, _ in notified.items():
            del notified[k]                     # a new setup starts fresh and reports what exists now
    mailer.store["cfg"] = c
    audit(user, request.client.host, "alert_email_settings", enabled=c["enabled"], host=c["host"],
          port=c["port"], to=len(c["to"]), password_changed=pw is not None)
    return mail_view()


@router.post("/email/test")
def mail_test(request: Request, user: str = Depends(current_user)):
    try:
        mailer.send("AdminPanel test message from " + socket.gethostname(),
                    "This is a test message from the AdminPanel on " + socket.gethostname() +
                    ".\nIf you can read it, alert emails will reach you.\n")
    except mailer.MailError as e:
        audit(user, request.client.host, "alert_email_test_failed", error=str(e)[:200])
        raise HTTPException(400, str(e))
    audit(user, request.client.host, "alert_email_test")
    return {"ok": True}


def compose(new, before, gone, host, icons=False, lines_for=None):
    """The subject and the text of one notification. lines_for(alert) (7.9.40, email only) gives lines to show under an
    alert: the last lines a failed job wrote."""
    lines = []
    if new:
        lines.append("New problems on " + host + ":")
        for a in new:
            mark = ("\u26d4 " if a["severity"] == "critical" else "\u26a0\ufe0f ") if icons else ""
            lines.append("  " + mark + "[" + a["severity"].upper() + "] " + a["title"] + (" - " + a["detail"] if a["detail"] else ""))
            more = lines_for(a) if lines_for else []
            if more:
                lines += ["", "    The last lines it wrote:"] + ["    | " + x for x in more] + [""]
    if gone:
        lines += ["", ("\u2705 " if icons else "") + "No longer a problem:"] + ["  " + str((before[k] or {}).get("title") or k.split("|")[0]) for k in gone]
    lines += ["", "Open the Alerts page of the AdminPanel for details."]
    subject = f"[{host}] " + (f"{len(new)} new alert" + ("s" if len(new) != 1 else "") if new else "alerts cleared")
    return subject, "\n".join(lines) + "\n"


def deliver(state, active, send, host, icons=False, lines_for=None):
    """Tell one channel about what is new and what has cleared since it was last told. Returns True if it sent."""
    now = {a["id"] + "|" + a["severity"]: a for a in active}
    before = dict(state.items())
    new = [a for k, a in now.items() if k not in before]
    gone = [k for k in before if k not in now]
    if not new and not gone:
        return False
    subject, text = compose(new, before, gone, host, icons, lines_for)
    send(subject, text)                         # if this raises nothing is recorded, so the next check tries again
    for k in gone:
        del state[k]
    for k in now:
        if k not in before:
            state[k] = {"t": int(time.time()), "title": now[k]["title"]}
    return True


def notify_once():
    """One check: tell every switched-on channel (email, Telegram, WhatsApp) about anything new or cleared.
    Each channel keeps its own record, so one that is down does not repeat messages on the others.
    Returns True if anything was sent."""
    c = mailer.get()
    chans = []
    seen = {}

    def job_lines(a):                         # 7.9.40: a failed job's last lines, read once per check, for email only
        if not str(a.get("id", "")).startswith("ctr-job:"):
            return []
        if a["id"] not in seen:
            import containerhealth
            seen[a["id"]] = containerhealth.job_output(a)
        return seen[a["id"]]
    if c["enabled"]:
        chans.append(("email", notified, lambda subject, text: mailer.send(subject, text, c), False, job_lines))
    for name in chatalerts.enabled_channels():
        if chatalerts.ready(name):      # chat (Telegram, WhatsApp) passes through others' servers: the alert only, no output
            chans.append((name, chatalerts.states[name], lambda subject, text, n=name: chatalerts.send(n, subject + "\n\n" + text), True, None))
    if not chans:
        return False
    try:                                      # 7.9.52: a whole-server maintenance that holds alerts holds them here too;
        import mobilemaint                    # what is still wrong when it ends is new to the channels then, and is sent
        if mobilemaint.muting():
            return False
    except Exception:
        pass
    cfg, active, _ = scan()
    host = socket.gethostname()
    sent, errors = False, []
    for name, state, send, icons, lines_for in chans:
        try:
            sent = deliver(state, active, send, host, icons, lines_for) or sent
        except (mailer.MailError, chatalerts.ChatError) as e:
            errors.append(name + ": " + str(e))
    if errors:
        raise RuntimeError("; ".join(errors))
    return sent


def watcher():
    failing = False
    time.sleep(30)
    while True:
        try:
            notify_once()
            failing = False
        except Exception as e:                  # keep the loop alive whatever happens
            if not failing:                     # one audit line per run of failures, not one per check
                audit("system", "-", "alert_notify_failed", error=str(e)[:300])
            failing = True
        time.sleep(CHECK_EVERY)


def start_watcher():
    threading.Thread(target=watcher, name="alert-notify", daemon=True).start()
