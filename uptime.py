"""Uptime monitors, in the manner of Uptime Kuma (7.9.41).

A monitor checks one thing every so often and records each check (a heartbeat): whether it was up, how long it took and,
when it was not, why. Kinds:
  http       a web address answers with a status below 400 (after redirects), optionally containing a word; for https
             the certificate is checked (unless told not to) and its expiry date is read
  tcp        something accepts a connection on host:port
  ping       a host answers ping (round-trip time)
  container  a container on this server is running, and not unhealthy
  service    a systemd service on this server is active

A monitor is down after its check fails more times in a row than its retries allow; until then it is pending. During a
maintenance window (7.9.49, uptimemaint.py) it is not checked and its status is "maintenance". A monitor
that is down is a critical alert, and a certificate that expires within its warning days is a warning (alerts.py), so they
reach email and chat like any other alert. Heartbeats are kept 30 days. Everyone may look; administrators add, change,
pause and remove monitors (roles.py, ADMIN_WRITE).

The checks run in the panel, as the panel account: an http monitor fetches its address from this server, a ping or tcp
monitor reaches out from this server. No password may be put in an address.
"""
import ipaddress, re, secrets, socket, ssl, subprocess, threading, time, urllib.error, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
from typing import Literal, Optional
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from audit import audit
from auth import current_user
import store

router = APIRouter(prefix="/api/uptime")

monitors = store.PersistentDict("uptime_monitors")
KEEP = 30 * 86400                  # heartbeats kept this long
MAX_MONITORS = 50
BEATS_SHOWN = 60                   # the heartbeat bar on the list
POINTS = 240                       # about this many points in a history answer
RANGES = {"1h": 3600, "6h": 6 * 3600, "24h": 86400, "7d": 7 * 86400, "30d": 30 * 86400}   # 6h since 7.9.43 (the Dashboard)
TICK = 5                           # seconds between looks at what is due
WORKERS = 8                        # checks at the same time
BODY_MAX = 1024 * 1024             # how much of a page is read for its keyword
CERT_EVERY = 6 * 3600              # how often a certificate's expiry is read again
PING = "/usr/bin/ping"
UA = "AdminPanel-Uptime/1 (+https://github.com/kofas3690/AdminPanel)"

HOST_RE = re.compile(r"(?=.{1,253}$)[A-Za-z0-9](?:[A-Za-z0-9-]{0,62}[A-Za-z0-9])?(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,62}[A-Za-z0-9])?)*\.?")
CTR_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}")
ID_RE = re.compile(r"[0-9a-f]{12}")
CTRL_RE = re.compile(r"[\x00-\x1f\x7f]")

with store._lock:
    store._conn.execute("CREATE TABLE IF NOT EXISTS uptime_beats (mid TEXT, ts INTEGER, ok INTEGER, ms REAL, msg TEXT)")
    store._conn.execute("CREATE INDEX IF NOT EXISTS uptime_beats_mid_ts ON uptime_beats (mid, ts)")
    store._conn.commit()

_lock = threading.Lock()
_state = {}                        # id -> {status, fails, last, ms, msg, since, cert_days, cert_at, running}
_ctr_cache = {"t": 0.0, "list": None}


# ---- what a monitor is ------------------------------------------------------------------------

class Monitor(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    kind: Literal["http", "tcp", "ping", "container", "service"]
    target: str = Field(min_length=1, max_length=500)
    interval: int = Field(60, ge=20, le=3600)           # seconds between checks
    timeout: int = Field(10, ge=1, le=30)               # seconds a check may take
    retries: int = Field(1, ge=0, le=5)                 # failures in a row before it is down
    keyword: str = Field("", max_length=100)            # http: the page must contain this
    ignore_tls: bool = False                            # http: accept a certificate that cannot be checked
    cert_days: int = Field(14, ge=0, le=90)             # http: warn this many days before the certificate expires; 0: never


def host_ok(h):
    """A host name, or an IPv4 or IPv6 address; never something that reads as an option."""
    if not h or h.startswith("-") or len(h) > 253:
        return False
    try:
        ipaddress.ip_address(h)
        return True
    except ValueError:
        return bool(HOST_RE.fullmatch(h))


def clean(m: Monitor):
    """The monitor as it is saved, or HTTPException(400) saying what is wrong."""
    name = " ".join(m.name.split())
    if not name or CTRL_RE.search(m.name):
        raise HTTPException(400, "Give the monitor a name.")
    t = m.target.strip()
    if CTRL_RE.search(t) or " " in t:
        raise HTTPException(400, "The target has a space or a control character in it.")
    if m.kind == "http":
        u = urllib.parse.urlsplit(t)
        if u.scheme not in ("http", "https") or not u.hostname:
            raise HTTPException(400, "A web address starts with http:// or https:// and has a host, such as https://example.com/health.")
        if u.username or u.password:
            raise HTTPException(400, "Put no user name or password in the address: it would be stored and shown.")
        if not host_ok(u.hostname.strip("[]")):
            raise HTTPException(400, "The address's host is not a name or an address.")
        try:
            u.port
        except ValueError:
            raise HTTPException(400, "The address's port is not a number from 1 to 65535.")
    elif m.kind == "tcp":
        host, _, port = t.rpartition(":")
        host = host.strip("[]")
        if not host_ok(host) or not port.isdigit() or not 1 <= int(port) <= 65535:
            raise HTTPException(400, "A TCP target is host:port, such as db.example.com:5432 or [2001:db8::1]:22.")
    elif m.kind == "ping":
        if not host_ok(t):
            raise HTTPException(400, "A ping target is a host name or an address.")
    elif m.kind == "container":
        if not CTR_RE.fullmatch(t):
            raise HTTPException(400, "A container target is the container's name.")
    elif m.kind == "service":
        import units
        if not t.endswith((".service", ".socket", ".timer", ".path", ".target")):
            t += ".service"                             # nginx means nginx.service, as systemctl reads it
        if not units.UNIT_RE.fullmatch(t):
            raise HTTPException(400, "A service target is a systemd unit name, such as nginx.service.")
    kw = m.keyword.strip()
    if kw and (m.kind != "http" or CTRL_RE.search(kw)):
        raise HTTPException(400, "A keyword is for a web address only, on one line.")
    return {"name": name, "kind": m.kind, "target": t, "interval": m.interval, "timeout": m.timeout, "retries": m.retries,
            "keyword": kw, "ignore_tls": bool(m.ignore_tls and m.kind == "http"), "cert_days": m.cert_days if m.kind == "http" else 0}


# ---- the checks: each returns (ok, ms, msg, cert_days or None) --------------------------------

class _NoAuthRedirect(urllib.request.HTTPRedirectHandler):
    """Follows redirects to http and https only (urllib's default also allows ftp)."""
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if urllib.parse.urlsplit(newurl).scheme not in ("http", "https"):
            return None
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def check_http(m):
    ctx = ssl.create_default_context()
    if m.get("ignore_tls"):
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
    opener = urllib.request.build_opener(urllib.request.HTTPSHandler(context=ctx), _NoAuthRedirect(), urllib.request.ProxyHandler({}))
    req = urllib.request.Request(m["target"], headers={"User-Agent": UA, "Accept": "*/*"})
    t0 = time.monotonic()
    try:
        with opener.open(req, timeout=m["timeout"]) as r:
            code = r.status
            body = r.read(BODY_MAX) if m.get("keyword") else b""
    except urllib.error.HTTPError as e:
        code, body = e.code, b""
    except urllib.error.URLError as e:
        return False, None, _reason(e.reason), None
    except (socket.timeout, TimeoutError):
        return False, None, f"No answer within {m['timeout']} seconds", None
    except (OSError, ValueError, ssl.SSLError) as e:
        return False, None, _reason(e), None
    ms = round((time.monotonic() - t0) * 1000, 1)
    if code >= 400:
        return False, ms, f"It answered with status {code}", None
    if 300 <= code < 400:                              # redirects to http and https are followed; this one was not
        return False, ms, f"It redirects (status {code}) to an address that is not http or https", None
    if m.get("keyword") and m["keyword"].encode() not in body:
        return False, ms, f"Status {code}, but the page does not contain \"{m['keyword']}\"", None
    return True, ms, f"Status {code}", None


def _reason(e):
    s = str(e)
    if isinstance(e, ssl.SSLCertVerificationError) or "CERTIFICATE_VERIFY_FAILED" in s:
        return "Its certificate cannot be checked: " + (getattr(e, "verify_message", "") or s)[:150]
    if isinstance(e, socket.gaierror) or "Name or service not known" in s or "nodename nor servname" in s:
        return "The name does not resolve (DNS)"
    if isinstance(e, ConnectionRefusedError) or "Connection refused" in s:
        return "Connection refused"
    if isinstance(e, (socket.timeout, TimeoutError)) or "timed out" in s:
        return "No answer in time"
    return s[:200] or e.__class__.__name__


def cert_days(m):
    """Days until the certificate of an https monitor's host expires, or None when it cannot be read."""
    u = urllib.parse.urlsplit(m["target"])
    if u.scheme != "https" or m.get("ignore_tls"):
        return None
    try:
        ctx = ssl.create_default_context()
        with socket.create_connection((u.hostname, u.port or 443), timeout=m["timeout"]) as s:
            with ctx.wrap_socket(s, server_hostname=u.hostname) as t:
                end = ssl.cert_time_to_seconds(t.getpeercert()["notAfter"])
    except (OSError, ValueError, KeyError, ssl.SSLError):
        return None
    return int((end - time.time()) // 86400)


def check_tcp(m):
    host, _, port = m["target"].rpartition(":")
    t0 = time.monotonic()
    try:
        with socket.create_connection((host.strip("[]"), int(port)), timeout=m["timeout"]):
            pass
    except OSError as e:
        return False, None, _reason(e), None
    return True, round((time.monotonic() - t0) * 1000, 1), f"Port {port} is open", None


def check_ping(m):
    try:
        r = subprocess.run([PING, "-c", "1", "-W", str(m["timeout"]), "-n", "--", m["target"]], capture_output=True, text=True,
                           timeout=m["timeout"] + 5)
    except FileNotFoundError:
        return False, None, "ping is not installed (package iputils-ping, or iputils)", None
    except subprocess.TimeoutExpired:
        return False, None, "No answer in time", None
    t = re.search(r"time[=<]([0-9.]+) ?ms", r.stdout)
    if r.returncode == 0 and t:
        return True, float(t.group(1)), "It answers", None
    err = (r.stderr or "").strip().splitlines()
    return False, None, (err[-1][:200] if err else "No answer"), None


def _containers():
    now = time.time()
    if _ctr_cache["list"] is None or now - _ctr_cache["t"] > 30:
        import containers, json
        _ctr_cache["list"] = json.loads(containers.run("list", timeout=60).stdout).get("containers", [])
        _ctr_cache["t"] = now
    return _ctr_cache["list"]


def check_container(m):
    try:
        c = next((x for x in _containers() if x.get("name") == m["target"]), None)
    except Exception as e:
        return False, None, "Docker cannot be asked: " + str(e)[:150], None
    if not c:
        return False, None, "There is no container of that name", None
    if c.get("state") != "running":
        return False, None, f"It is {c.get('state') or 'not running'}" + (f" ({c['status']})" if c.get("status") else ""), None
    if c.get("health") == "unhealthy":
        return False, None, "It runs, but its health check fails (unhealthy)", None
    return True, None, "Running" + (", healthy" if c.get("health") == "healthy" else ""), None


def check_service(m):
    try:
        r = subprocess.run(["systemctl", "is-active", "--", m["target"]], capture_output=True, text=True, timeout=m["timeout"] + 5)
    except (OSError, subprocess.TimeoutExpired) as e:
        return False, None, str(e)[:200], None
    st = r.stdout.strip() or "unknown"
    return st == "active", None, "Active" if st == "active" else f"It is {st}", None


CHECKS = {"http": check_http, "tcp": check_tcp, "ping": check_ping, "container": check_container, "service": check_service}


def run_check(mid, m, now=None):
    """Check one monitor now, record its heartbeat and its state. Returns the state."""
    now = now or time.time()
    try:
        ok, ms, msg = CHECKS[m["kind"]](m)[:3]
    except Exception as e:                     # a check must never stop the others
        ok, ms, msg = False, None, "The check failed: " + str(e)[:150]
    with _lock:
        before = dict(_state.get(mid) or {})
    cert_due = m["kind"] == "http" and ok and bool(m.get("cert_days")) and now - before.get("cert_at", 0) >= CERT_EVERY
    cd = cert_days(m) if cert_due else None
    with store._lock:
        store._conn.execute("INSERT INTO uptime_beats (mid, ts, ok, ms, msg) VALUES (?,?,?,?,?)", (mid, int(now), 1 if ok else 0, ms, msg[:300]))
        store._conn.commit()
    with _lock:
        st = _state.setdefault(mid, {})
        fails = 0 if ok else st.get("fails", 0) + 1
        status = "up" if ok else ("down" if fails > m.get("retries", 1) else "pending")
        if ("up" if ok else "fail") != ("up" if st.get("status") == "up" else "fail" if st.get("status") else None):
            st["since"] = int(now)                     # since it came up, or since its first failure
        st.update(status=status, fails=fails, last=int(now), ms=ms, msg=msg[:300], running=False)
        if cert_due:
            st.update(cert_days=cd, cert_at=now)
        return dict(st)


# ---- the loop ------------------------------------------------------------------------------

_pool = None
_last_clean = [0.0]


def maint(mid, now=None):
    """The maintenance window a monitor is in now: (id, window, end), or None (7.9.49)."""
    try:
        import uptimemaint
        return uptimemaint.active_for(mid, now)
    except Exception:
        return None


def _periods(mid, t0, t1):
    """The maintenance windows over t0 to t1, for the history chart (7.9.49)."""
    try:
        import uptimemaint
        return uptimemaint.periods(mid, t0, t1)
    except Exception:
        return []


def due(now=None):
    """The monitors whose check is due: [(id, monitor)]. None during a maintenance window; after one, a monitor starts
    afresh (checked at once, its failures before the window forgotten)."""
    now = now or time.time()
    out = []
    for mid, m in monitors.items():
        if m.get("paused"):
            continue
        in_maint = maint(mid, now) is not None
        with _lock:
            st = _state.get(mid) or {}
            if in_maint:
                _state.setdefault(mid, {})["maint"] = True
                continue
            if st.get("maint"):
                _state.pop(mid, None)
                st = {}
            if st.get("running") or now - st.get("last", 0) < m.get("interval", 60):
                continue
            _state.setdefault(mid, {})["running"] = True
        out.append((mid, m))
    return out


def clean_old(now=None):
    now = now or time.time()
    with store._lock:                                  # the heartbeats of removed monitors go too (kv keys are the ids)
        store._conn.execute("DELETE FROM uptime_beats WHERE ts < ?", (int(now - KEEP),))
        store._conn.execute("DELETE FROM uptime_beats WHERE mid NOT IN (SELECT k FROM kv WHERE ns = ?)", (monitors.ns,))
        store._conn.commit()


def _guarded(mid, m):
    try:
        run_check(mid, m)
    finally:
        with _lock:
            if mid in _state:
                _state[mid]["running"] = False


def _loop():
    time.sleep(15)
    while True:
        try:
            for mid, m in due():
                _pool.submit(_guarded, mid, m)
            if time.time() - _last_clean[0] > 3600:
                clean_old()
                _last_clean[0] = time.time()
        except Exception:
            pass
        time.sleep(TICK)


def start():
    global _pool
    _pool = ThreadPoolExecutor(max_workers=WORKERS, thread_name_prefix="uptime")
    threading.Thread(target=_loop, name="uptime", daemon=True).start()


# ---- what the page and the alerts read ---------------------------------------------------------------

def _uptime(mid, since):
    with store._lock:
        n, up, avg = store._conn.execute("SELECT COUNT(*), SUM(ok), AVG(CASE WHEN ok=1 THEN ms END) FROM uptime_beats WHERE mid=? AND ts>=?",
                                         (mid, int(since))).fetchone()
    return (round(100.0 * (up or 0) / n, 2) if n else None), (round(avg, 1) if avg is not None else None)


def beats(mid, n=BEATS_SHOWN):
    with store._lock:
        rows = store._conn.execute("SELECT ts, ok, ms, msg FROM uptime_beats WHERE mid=? ORDER BY ts DESC LIMIT ?", (mid, n)).fetchall()
    return [{"t": t, "ok": bool(ok), "ms": ms, "msg": msg} for t, ok, ms, msg in reversed(rows)]


def view(mid, m, now=None):
    now = now or time.time()
    with _lock:
        st = dict(_state.get(mid) or {})
    up24, avg24 = _uptime(mid, now - 86400)
    up7, _ = _uptime(mid, now - 7 * 86400)
    up30, _ = _uptime(mid, now - 30 * 86400)
    mw = None if m.get("paused") else maint(mid, now)
    status = "paused" if m.get("paused") else "maintenance" if mw else st.get("status") or "waiting"
    return {"id": mid, "maintenance": {"id": mw[0], "title": mw[1]["title"], "until": mw[2]} if mw else None, **{k: m.get(k) for k in ("name", "kind", "target", "interval", "timeout", "retries", "keyword", "ignore_tls", "cert_days")},
            "paused": bool(m.get("paused")), "status": status, "msg": st.get("msg", ""), "last": st.get("last"), "ms": st.get("ms"),
            "since": st.get("since"), "cert_left": st.get("cert_days"), "up24": up24, "up7d": up7, "up30d": up30, "avg24": avg24,
            "beats": beats(mid)}


def history(mid, seconds, now=None):
    """About POINTS buckets over the range: {t, ok (0 to 1, the share up), ms (the average when up), n}."""
    now = now or time.time()
    return history_between(mid, now - seconds, now)


def history_between(mid, start, end):
    """The same from start to end (Unix seconds); 7.9.43, for the Dashboard's zoom."""
    step = max(60, int((end - start) // POINTS))
    with store._lock:
        rows = store._conn.execute("SELECT (ts / ?) * ?, COUNT(*), SUM(ok), AVG(CASE WHEN ok=1 THEN ms END) FROM uptime_beats "
                                   "WHERE mid=? AND ts>=? AND ts<=? GROUP BY ts / ? ORDER BY 1", (step, step, mid, int(start), int(end), step)).fetchall()
    return {"step": step, "points": [{"t": t, "n": n, "ok": round((u or 0) / n, 3), "ms": round(a, 1) if a is not None else None} for t, n, u, a in rows]}


def alerts():
    """For alerts.py: a monitor that is down (critical), a certificate that expires soon (warning)."""
    out = []
    for mid, m in monitors.items():
        if m.get("paused"):
            continue
        with _lock:
            st = dict(_state.get(mid) or {})
        link = "/uptime.html#" + mid
        if st.get("status") == "down" and maint(mid) is None:
            when = time.strftime("%Y-%m-%d %H:%M", time.localtime(st["since"])) if st.get("since") else ""
            out.append({"kind": "uptime", "id": "uptime-down:" + mid, "severity": "critical", "link": link,
                        "title": f"{m['name']} is down", "detail": (st.get("msg") or "") + (f" (since {when})" if when else "") +
                        f". {m['kind'].upper() if m['kind'] in ('http', 'tcp') else m['kind'].capitalize()}: {m['target']}"})
        cd = st.get("cert_days")
        if m.get("kind") == "http" and m.get("cert_days") and cd is not None and cd <= m["cert_days"]:
            out.append({"kind": "uptime", "id": "uptime-cert:" + mid, "severity": "warning" if cd > 3 else "critical", "link": link,
                        "title": f"The certificate of {m['name']} " + (f"expires in {cd} day" + ("s" if cd != 1 else "") if cd >= 0 else "has expired"),
                        "detail": f"{m['target']}: renew it (on its server, or Certificates if it is this one)."})
    return out


# ---- the API --------------------------------------------------------------------------------

def _get(mid):
    if not ID_RE.fullmatch(mid):
        raise HTTPException(400, "Not a monitor")
    m = monitors.get(mid)
    if not m:
        raise HTTPException(404, "No such monitor")
    return m


@router.get("")
def listing(user: str = Depends(current_user)):
    now = time.time()
    ms = sorted(monitors.items(), key=lambda kv: kv[1].get("name", "").lower())
    out = [view(mid, m, now) for mid, m in ms]
    count = {s: sum(1 for x in out if x["status"] == s) for s in ("up", "down", "pending", "paused", "waiting", "maintenance")}
    return {"monitors": out, "count": count, "max": MAX_MONITORS, "keep_days": KEEP // 86400}


@router.get("/series")
def series_route(rng: str = "24h", start: Optional[int] = None, end: Optional[int] = None, user: str = Depends(current_user)):
    """7.9.43, for the Dashboard: the response time of every monitor that has one (website, TCP port, ping), over a named
    range or a window, in one answer: {start, end, step, monitors: [{id, name, kind, status, points}]}."""
    import metrics
    t0, t1 = metrics.window(rng, start, end)            # the same ranges and window rules as the metrics
    out, step = [], max(60, int((t1 - t0) // POINTS))
    for mid, m in sorted(monitors.items(), key=lambda kv: kv[1].get("name", "").lower()):
        if m.get("kind") not in ("http", "tcp", "ping"):
            continue
        h = history_between(mid, t0, t1)
        with _lock:
            st = (_state.get(mid) or {}).get("status")
        st = "maintenance" if not m.get("paused") and maint(mid) else st
        out.append({"id": mid, "name": m.get("name", ""), "kind": m["kind"], "status": "paused" if m.get("paused") else st or "waiting", "points": h["points"],
                    "maintenance": _periods(mid, t0, t1)})
    return {"start": t0, "end": t1, "step": step, "monitors": out}


@router.get("/{mid}/history")
def history_route(mid: str, rng: str = "24h", start: Optional[int] = None, end: Optional[int] = None, user: str = Depends(current_user)):
    _get(mid)
    if start is None and end is None and rng not in RANGES:
        raise HTTPException(400, "Range is 1h, 6h, 24h, 7d or 30d")
    import metrics
    t0, t1 = metrics.window(rng, start, end)
    return {**history_between(mid, t0, t1), "start": t0, "end": t1, "maintenance": _periods(mid, t0, t1)}


@router.post("")
def create(body: Monitor, request: Request, user: str = Depends(current_user)):
    m = clean(body)
    if len(monitors.items()) >= MAX_MONITORS:
        raise HTTPException(400, f"At most {MAX_MONITORS} monitors.")
    mid = secrets.token_hex(6)
    monitors[mid] = {**m, "paused": False, "by": user, "created": int(time.time())}
    audit(user, request.client.host, "uptime_add", target=m["name"][:60], kind=m["kind"])
    return view(mid, monitors.get(mid))


@router.put("/{mid}")
def change(mid: str, body: Monitor, request: Request, user: str = Depends(current_user)):
    old = _get(mid)
    m = clean(body)
    monitors[mid] = {**old, **m}
    if (old.get("kind"), old.get("target")) != (m["kind"], m["target"]):
        with _lock:                                     # a new target starts afresh; its old heartbeats stay in its history
            _state.pop(mid, None)
    audit(user, request.client.host, "uptime_change", target=m["name"][:60], kind=m["kind"])
    return view(mid, monitors.get(mid))


class Pause(BaseModel):
    paused: bool


@router.post("/{mid}/pause")
def pause(mid: str, body: Pause, request: Request, user: str = Depends(current_user)):
    m = _get(mid)
    monitors[mid] = {**m, "paused": body.paused}
    if body.paused:
        with _lock:
            _state.pop(mid, None)
    audit(user, request.client.host, "uptime_pause" if body.paused else "uptime_resume", target=m["name"][:60])
    return view(mid, monitors.get(mid))


@router.post("/{mid}/check")
def check_now(mid: str, request: Request, user: str = Depends(current_user)):
    m = _get(mid)
    with _lock:
        if (_state.get(mid) or {}).get("running"):
            raise HTTPException(409, "It is being checked right now.")
        _state.setdefault(mid, {})["running"] = True
    try:
        run_check(mid, m)
    finally:
        with _lock:
            _state.setdefault(mid, {})["running"] = False
    return view(mid, monitors.get(mid))


@router.delete("/{mid}")
def remove(mid: str, request: Request, user: str = Depends(current_user)):
    m = _get(mid)
    monitors.pop(mid)
    with _lock:
        _state.pop(mid, None)
    with store._lock:
        store._conn.execute("DELETE FROM uptime_beats WHERE mid=?", (mid,))
        store._conn.commit()
    audit(user, request.client.host, "uptime_remove", target=m["name"][:60])
    return {"ok": True}
