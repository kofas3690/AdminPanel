"""Is this server's clock right? (6.65.0) Used by the Date & time page, the alerts, the phone and adminpanel-selfcheck.

Sign-in codes (two-step verification), certificates and update signatures all depend on the time, so a clock that
is wrong breaks them in confusing ways: on 30 Nov 2026 a test server paused for a day came back 5 hours slow, and
every 6-digit code was refused. This tells:
  off        network time (NTP) is switched off, so nothing corrects the clock
  far        the clock is not synchronized and differs from the machine's hardware clock by more than 2 minutes
             (after a pause or suspend of a virtual machine, the hardware clock is usually the right one)
  unsynced   network time is on, but has not confirmed the time for 30 minutes; with chrony, says whether it reaches
             any usable time server (Ubuntu's NTS servers need TCP port 4460 out)
It only reads (timedatectl, systemctl is-active, chronyc), needs no privileges and uses only the standard library,
so `python3 /opt/adminpanel/clockhealth.py` works on its own. Fixing goes through the root helper adminpanel-time
(resync, from-rtc), from the Date & time page."""
import datetime, json, subprocess, sys, time

TIMEDATECTL = "/usr/bin/timedatectl"
SYSTEMCTL = "/usr/bin/systemctl"
CHRONYC = "/usr/bin/chronyc"
ENV = {"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LC_ALL": "C"}
FAR = 120                       # seconds
UNSYNCED_FOR = 30 * 60          # seconds before "not synchronized" is a problem (it is normal for a while after boot)
SERVICES = ("chrony", "systemd-timesyncd", "ntpsec", "ntp", "openntpd")
_first_unsynced = [None]


def _run(args, timeout=8):
    try:
        r = subprocess.run(args, capture_output=True, text=True, timeout=timeout, env=ENV, stdin=subprocess.DEVNULL)
        return r.returncode, r.stdout
    except (OSError, subprocess.TimeoutExpired):
        return None, ""


def _props():
    rc, out = _run([TIMEDATECTL, "show"])
    p = {}
    for line in out.splitlines():
        k, _, v = line.partition("=")
        p[k] = v
    return p


def _stamp(v):
    """'Mon 2026-11-30 20:53:05 GMT' -> naive datetime (both stamps are printed in the same zone)."""
    parts = (v or "").split()
    if len(parts) < 3:
        return None
    try:
        return datetime.datetime.strptime(parts[1] + " " + parts[2], "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return None


def service():
    for s in SERVICES:
        rc, out = _run([SYSTEMCTL, "is-active", s + ".service"], 5)
        if out.strip() == "active":
            return s
    return ""


def chrony_sources():
    """(usable, total) time servers chrony knows, or None. Usable: selected or combined (* or +)."""
    rc, out = _run([CHRONYC, "-n", "-c", "sources"], 6)
    if rc != 0:
        return None
    rows = [l.split(",") for l in out.splitlines() if l.count(",") >= 2]
    return sum(1 for r in rows if r[1] in ("*", "+")), len(rows)


STATE_WORDS = {"*": "in use", "+": "usable", "-": "usable, not chosen", "?": "not reached", "x": "seems wrong", "~": "too unsteady"}


def chrony_list():
    """7.9.35: chrony's time servers with how each is doing: [{name, state, words}], at most 20; [] when none or no chrony."""
    rc, out = _run([CHRONYC, "-n", "-c", "sources"], 6)
    if rc != 0:
        return []
    rows = [l.split(",") for l in out.splitlines() if l.count(",") >= 2]
    return [{"name": r[2][:100], "state": r[1][:1], "words": STATE_WORDS.get(r[1][:1], "")} for r in rows if r[0] in ("^", "=")][:20]


def info(now=None):
    p = _props()
    now = time.time() if now is None else now
    ntp, synced = p.get("NTP") == "yes", p.get("NTPSynchronized") == "yes"
    t, rtc = _stamp(p.get("TimeUSec")), _stamp(p.get("RTCTimeUSec"))
    rtc_offset = int((t - rtc).total_seconds()) if (t and rtc and p.get("LocalRTC") != "yes") else None
    svc = service() if p else ""
    src = chrony_sources() if svc == "chrony" else None
    if synced or not ntp:
        _first_unsynced[0] = None
    elif _first_unsynced[0] is None:
        _first_unsynced[0] = now
    problem, title, hint = "", "", ""
    if not p:
        pass                                            # no timedatectl (a container): nothing to say
    elif not synced and rtc_offset is not None and abs(rtc_offset) > FAR:
        mins = abs(rtc_offset) / 60
        side = "behind" if rtc_offset < 0 else "ahead of"
        problem = "far"
        title = f"The clock is {_age(mins)} {side} the hardware clock and not synchronized"
        hint = ("Sign-in codes fail while the clock is wrong. If the hardware clock is right (usual after a virtual machine was paused), "
                "use Set the clock from the hardware clock on the Date & time page, or: sudo hwclock --hctosys. "
                "Then Restart network time, or: sudo systemctl restart " + (svc or "chrony") + ".")
    elif not ntp:
        problem = "off"
        title = "Network time is off"
        hint = "Nothing corrects the clock. Turn network time on on the Date & time page, or: sudo timedatectl set-ntp true"
    elif not synced and _first_unsynced[0] is not None and now - _first_unsynced[0] >= UNSYNCED_FOR:
        problem = "unsynced"
        title = "The clock has not been synchronized for 30 minutes"
        if src is not None and src[1] and not src[0]:
            hint = (f"chrony reaches none of its {src[1]} time servers in a usable way. Restart network time on the Date & time page "
                    "(or: sudo systemctl restart chrony), then check: chronyc sources should show a line starting with ^*. "
                    "If all stay ^?, the network may block NTS (TCP port 4460 out): then add plain NTP servers (UDP port 123) under "
                    "Time servers on the Date & time page.")
        else:
            hint = "Restart network time on the Date & time page, or: sudo systemctl restart " + (svc or "chrony") + ". Check with: timedatectl"
    return {"available": bool(p), "ntp": ntp, "synced": synced, "service": svc, "rtc_offset": rtc_offset,
            "sources": {"usable": src[0], "total": src[1]} if src else None,
            "problem": problem, "title": title, "hint": hint}


def _age(mins):
    return f"{mins:.0f} minutes" if mins < 120 else f"{mins / 60:.1f} hours"


def line(i):
    """The self-check's line: OK ..., WARN ... or SKIP ... (it runs once, so it cannot wait 30 minutes to be sure)."""
    if not i["available"]:
        return "SKIP timedatectl is not available here"
    if i["problem"]:
        return f"WARN {i['title']}. {i['hint']}"
    if i["synced"]:
        return "OK the clock is synchronized" + (f" ({i['service']})" if i["service"] else "")
    if i["ntp"] and i["sources"] and i["sources"]["total"] and not i["sources"]["usable"]:
        return (f"WARN the clock is not synchronized: chrony reaches none of its {i['sources']['total']} time servers in a usable way. "
                "Try: sudo systemctl restart chrony   then: chronyc sources (a line should start with ^*). "
                "If all stay ^?, the network may block NTS (TCP port 4460 out).")
    return "OK network time is on; the clock is not synchronized yet (normal for a while after starting)"


if __name__ == "__main__":
    print(line(info()))
    sys.exit(0)
