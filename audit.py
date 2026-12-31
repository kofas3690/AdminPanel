import json, syslog, time
from contextvars import ContextVar

from paths import AUDIT_FILE as AUDIT


phone_tag = ContextVar("phone_tag", default="")      # 7.9.129: a phone's id while it uses a function shared with the web


def audit(user, ip, event, **detail):
    if phone_tag.get() and "phone" not in detail:
        detail["phone"] = phone_tag.get()
    line = json.dumps({
        "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "user": user, "ip": ip, "event": event, **detail,
    })
    with AUDIT.open("a") as f:
        f.write(line + "\n")
    # A second copy outside the panel's own files: the panel account cannot edit the journal.
    try:
        syslog.openlog("adminpanel-audit", 0, syslog.LOG_AUTH)
        syslog.syslog(syslog.LOG_INFO, line)
    except Exception:
        pass
