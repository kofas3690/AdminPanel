import json, re, subprocess, time
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from auth import current_user

router = APIRouter(prefix="/api/journal")

JOURNALCTL = "/usr/bin/journalctl"
ENV = {"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LC_ALL": "C"}
NAME_RE = re.compile(r"[A-Za-z0-9_](?:[A-Za-z0-9:_.@-]|\\x[0-9a-f]{2}){0,200}")
CURSOR_RE = re.compile(r"[A-Za-z0-9=;_.:-]{1,400}")
RANGES = {"1h": ["--since=-1h"], "6h": ["--since=-6h"], "24h": ["--since=-24h"],
          "7d": ["--since=-7d"], "boot": ["--boot"], "prevboot": ["--boot=-1"], "all": []}
SPAN = {"1h": 3600, "6h": 21600, "24h": 86400, "7d": 604800}
MIN_SPAN = 60
BUCKETS = 120
STEPS = (1, 2, 5, 10, 15, 30, 60, 120, 300, 600, 900, 1800, 3600, 7200, 10800, 21600, 43200, 86400, 172800, 604800)
VOLUME_MAX, VOLUME_SECONDS = 500_000, 20
# The fields an expanded entry shows. A curated list, not every field: _CMDLINE and the like can hold secrets
# that the message itself does not, and anyone signed in can read the journal page.
FIELDS = ("_SYSTEMD_UNIT", "_SYSTEMD_USER_UNIT", "SYSLOG_IDENTIFIER", "_COMM", "_EXE", "_PID", "_UID", "_GID",
          "_HOSTNAME", "_TRANSPORT", "PRIORITY", "SYSLOG_FACILITY", "CONTAINER_NAME", "CONTAINER_ID", "IMAGE_NAME",
          "UNIT", "MESSAGE_ID", "ERRNO", "CODE_FILE", "CODE_LINE", "CODE_FUNC", "_BOOT_ID")


# 7.9.100: the panel's own records say who signed in to it and from where: the copy of its audit log (adminpanel-audit)
# and its own service's lines (the web server's, which name each request's address). Only administrators see them
# here; the other roles see every other entry. (7.9.97 made sign-ins and sessions each account's own.)
PANEL_IDENTS = {"adminpanel-audit"}
PANEL_UNITS = {"adminpanel.service"}


def panel_own(e):
    return e.get("SYSLOG_IDENTIFIER") in PANEL_IDENTS or e.get("_SYSTEMD_UNIT") in PANEL_UNITS


def sees_all(user):
    try:
        import security
        return isinstance(user, str) and security.is_admin(user)
    except Exception:
        return False


def window(rng: str, start: Optional[int], end: Optional[int], now: Optional[float] = None):
    """journalctl's arguments for a time range or a window, and the window's ends when they are known."""
    now = int(now or time.time())
    if start is None and end is None:
        if rng not in RANGES:
            raise HTTPException(400, "Invalid time range")
        return RANGES[rng], ((now - SPAN[rng], now) if rng in SPAN else None)
    if start is None or end is None:
        raise HTTPException(400, "Give both start and end")
    end = min(end, now + 60)
    if start <= 0 or end - start < MIN_SPAN:
        raise HTTPException(400, "The window is at least a minute")
    return [f"--since=@{start}", f"--until=@{end}"], (start, end)


def filters(priority: int, unit: str, ident: str, q: str):
    args = []
    if 0 <= priority <= 7:
        args += ["-p", str(priority)]
    elif priority != -1:
        raise HTTPException(400, "Invalid priority")
    unit = unit.strip()
    if unit == "kernel":
        args.append("-k")
    elif unit:
        if not NAME_RE.fullmatch(unit):
            raise HTTPException(400, "Invalid unit name")
        args += ["-u", unit]
    ident = ident.strip()
    if ident:
        if not NAME_RE.fullmatch(ident):
            raise HTTPException(400, "Invalid identifier")
        args += ["-t", ident]
    q = q.strip()
    if q:
        if len(q) > 100 or any(ord(ch) < 32 for ch in q):
            raise HTTPException(400, "Invalid search text")
        args += [f"--grep={re.escape(q)}", "--case-sensitive=false"]
    return args


def prio_of(e):
    try:
        p = int(e.get("PRIORITY", 6))
    except (TypeError, ValueError):
        return 6
    return p if 0 <= p <= 7 else 6


def nice_step(span: int):
    want = span / BUCKETS
    return next((s for s in STEPS if s >= want), STEPS[-1])


def message(e):
    m = e.get("MESSAGE")
    if isinstance(m, list):
        try:
            return bytes(m).decode("utf-8", "replace")
        except Exception:
            return "[binary data]"
    return m if isinstance(m, str) else "[no text]"


@router.get("")
def entries(lines: int = 200, rng: str = "boot", priority: int = -1, unit: str = "", ident: str = "",
            q: str = "", after: str = "", start: Optional[int] = None, end: Optional[int] = None,
            user: str = Depends(current_user)):
    want = max(10, min(lines, 1000))
    everything = sees_all(user)
    # Others ask for more, so that hiding the panel's own lines still leaves about as many as asked for
    args = [JOURNALCTL, "--no-pager", "-o", "json", "-n", str(want if everything else min(want * 3, 3000))]
    if after:
        if not CURSOR_RE.fullmatch(after):
            raise HTTPException(400, "Invalid cursor")
        args.append(f"--after-cursor={after}")
    else:
        args += window(rng, start, end)[0]
    args += filters(priority, unit, ident, q)
    try:
        r = subprocess.run(args, capture_output=True, encoding="utf-8", errors="replace",
                           timeout=25, env=ENV, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        raise HTTPException(504, "The search took too long. Try a shorter time range.")
    if r.returncode != 0:
        raise HTTPException(400, (r.stderr or "journalctl failed").strip()[:200])

    out, cursor = [], after
    for line in r.stdout.splitlines():
        try:
            e = json.loads(line)
        except ValueError:
            continue
        c = e.get("__CURSOR") or ""
        cursor = c or cursor
        if not everything and panel_own(e):
            continue
        out.append({
            "t": int(e.get("__REALTIME_TIMESTAMP", 0) or 0) // 1000,
            "p": prio_of(e),
            "u": e.get("SYSLOG_IDENTIFIER") or e.get("_SYSTEMD_UNIT") or "",
            "b": e.get("_BOOT_ID") or "",
            "m": message(e)[:4000],
            "c": c if CURSOR_RE.fullmatch(c) else "",
        })
    return {"entries": out[-want:], "cursor": cursor}


@router.get("/volume")
def volume(rng: str = "24h", priority: int = -1, unit: str = "", ident: str = "", q: str = "",
           start: Optional[int] = None, end: Optional[int] = None, user: str = Depends(current_user)):
    """How many entries match, over time: the bar chart above the list, errors, warnings and the rest stacked.
    Reads only each entry's time and priority, and stops at 500,000 entries or 20 seconds (partial: true)."""
    when, span = window(rng, start, end)
    everything = sees_all(user)
    args = [JOURNALCTL, "--no-pager", "-o", "json", "--output-fields=PRIORITY" + ("" if everything else ",SYSLOG_IDENTIFIER,_SYSTEMD_UNIT")] + when + filters(priority, unit, ident, q)
    times, prios, partial = [], [], False
    deadline = time.monotonic() + VOLUME_SECONDS
    p = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL,
                         env=ENV, encoding="utf-8", errors="replace")
    try:
        for line in p.stdout:
            try:
                e = json.loads(line)
                if not everything and panel_own(e):
                    continue
                t = int(e.get("__REALTIME_TIMESTAMP", 0) or 0) // 1_000_000
            except (ValueError, TypeError, AttributeError):
                continue
            times.append(t); prios.append(prio_of(e))
            if len(times) >= VOLUME_MAX or time.monotonic() > deadline:
                partial = True
                break
    finally:
        if p.poll() is None:
            p.kill()
        err = p.stderr.read() if p.stderr else ""
        rc = p.wait()
    if rc not in (0, -9) and not partial and not times:
        raise HTTPException(400, (err or "journalctl failed").strip()[:200])
    if span is None:
        now = int(time.time())
        span = (min(times), max(max(times), min(times) + MIN_SPAN)) if times else (now - 3600, now)
    a, b = span
    step = nice_step(b - a)
    first = a - a % step
    n = (b - first) // step + 1
    bars = [[first + i * step, 0, 0, 0] for i in range(n)]
    for t, pr in zip(times, prios):
        i = (t - first) // step
        if 0 <= i < n:
            bars[i][1 if pr <= 3 else 2 if pr == 4 else 3] += 1
    return {"start": a, "end": b, "step": step, "total": len(times), "partial": partial,
            "buckets": [{"t": t, "err": x, "warn": y, "other": z} for t, x, y, z in bars]}


@router.get("/entry")
def entry(cursor: str, user: str = Depends(current_user)):
    """One entry's fields (a chosen few, see FIELDS), for the row that is opened."""
    if not CURSOR_RE.fullmatch(cursor):
        raise HTTPException(400, "Invalid cursor")
    p = subprocess.Popen([JOURNALCTL, "--no-pager", "-o", "json", f"--cursor={cursor}"], stdout=subprocess.PIPE,
                         stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL, env=ENV, encoding="utf-8", errors="replace")
    try:
        line = p.stdout.readline()
    finally:
        if p.poll() is None:
            p.kill()
        p.wait()
    try:
        e = json.loads(line)
    except ValueError:
        raise HTTPException(404, "That entry is no longer in the journal")
    if e.get("__CURSOR") != cursor:
        raise HTTPException(404, "That entry is no longer in the journal")
    if panel_own(e) and not sees_all(user):
        raise HTTPException(403, "The panel's own entries are for administrators")
    fields = {}
    for k in FIELDS:
        v = e.get(k)
        if isinstance(v, str) and v:
            fields[k] = v[:300]
    return {"t": int(e.get("__REALTIME_TIMESTAMP", 0) or 0) // 1000, "p": prio_of(e), "m": message(e)[:4000], "fields": fields}


@router.get("/identifiers")
def identifiers(user: str = Depends(current_user)):
    """Names that appear as the source of journal entries (the Identifier drop-down)."""
    try:
        r = subprocess.run([JOURNALCTL, "--no-pager", "-F", "SYSLOG_IDENTIFIER"], capture_output=True,
                           encoding="utf-8", errors="replace", timeout=25, env=ENV, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        raise HTTPException(504, "Listing the sources took too long.")
    if r.returncode != 0:
        raise HTTPException(400, (r.stderr or "journalctl failed").strip()[:200])
    hide = set() if sees_all(user) else PANEL_IDENTS
    names = sorted({n for n in r.stdout.splitlines() if NAME_RE.fullmatch(n) and n not in hide}, key=str.lower)
    return names[:500]
