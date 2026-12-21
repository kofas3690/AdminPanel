"""Container alerts (6.84.0): a container that is unhealthy, keeps restarting, was stopped for running out of memory,
stopped with an error, or has used a lot of CPU or memory for a while.

Once a minute the watcher asks the Docker helper (`health`: one docker inspect, reading only) and, when some container
runs and the use alerts are on, `stats`. It keeps a short memory in this process (restart counts of the last 15
minutes, since when a container has been over a limit, an out-of-memory stop seen in the last hour), so nothing is
written to disk but the settings. alerts.py asks alerts() for what is wrong now; email, chat and the phone
(mobileevents: container_unhealthy, container_restarting, container_oom, container_exited, container_cpu_high,
container_memory_high, screen `containers`) are told once per problem, as for every other alert.

Settings (administrators): on or off, the CPU and memory limits and for how many minutes, and containers muted (their
problems still show on the Alerts page under muted, but nobody is told).

7.9.18: Podman containers that run as systemd services (7.9.17). systemd restarts such a container by making a new one,
so its own restart count stays 0: the service's restart count (NRestarts) is added to it, and kept while the service is
between two containers. A service that systemd gave up on has no container at all; it is reported on its own.

7.9.29: containers on a schedule (7.9.24). Such a container is stopped between its runs, and a failed run leaves its
service failed, so it used to be reported as "stopped with an error", "is down: its service failed" and, on the Alerts
page, as a failed systemd unit. Now its last run is what counts: one alert, "The job NAME failed its last run", until a
run ends well (event container_job_failed, warning, screen containers), linked to its Runs tab.

7.9.61: a CPU and memory limit of its own for a container, set on the Dashboard's container graphs (or none at all: no
use alerts for it). A container without its own uses the limits above. GET /api/containers/health/limits gives every
container's limits, whether they are its own, and what the graphs need to draw them (the number of processors, and the
memory its percentage is of); PUT and DELETE /api/containers/health/limits/{name} change them (administrators). The
CPU and memory alerts now open the Dashboard at that container's graphs."""
import hashlib, json, re, subprocess, threading, time
from typing import Optional
from urllib.parse import urlencode
from datetime import datetime, timezone
from typing import List
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from auth import current_user
from audit import audit
from store import PersistentDict

router = APIRouter(prefix="/api/containers/health")
store = PersistentDict("container_health")
SUDO = "/usr/bin/sudo"
HELPER = "/usr/local/sbin/adminpanel-docker"
ENV = {"PATH": "/usr/bin:/bin", "LC_ALL": "C"}
NAME = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9_.-]{0,62}$")
DEFAULTS = {"enabled": True, "cpu": 90, "cpu_minutes": 10, "mem": 90, "mem_minutes": 5, "muted": []}
EVERY = 60                       # seconds between samples
LOOP_WINDOW = 15 * 60            # restarts counted over this long
LOOP_COUNT = 3                   # this many restarts in the window is a loop
OOM_KEEP = 3600                  # an out-of-memory stop is reported for an hour, even after the container started again
EXITED_KEEP = 24 * 3600          # a stop with an error is reported for a day
QUIET_CODES = (0, 137, 143)      # ended normally, or by docker stop (SIGKILL after the wait, SIGTERM)

_lock = threading.Lock()
_mem = {"sampled": 0, "ok": False, "error": "", "containers": [], "stats": {}, "restarts": {}, "over": {}, "oom": {}, "ncpu": 1,
        "services": [], "jobs": {}}


def settings():
    s = dict(DEFAULTS)
    s.update(store.get("cfg") or {})
    return s


MAX_LIMITS = 200


def own_limits():
    """7.9.61: {name: {"cpu": int or None, "mem": int or None, "off": bool}}; None is the default limit."""
    return dict(store.get("limits") or {})


def limits_for(name, cfg=None, own=None):
    """The CPU and memory limits that count for this container (% of the server's CPU, % of its memory limit or the
    server's memory), None when it has no use alerts, and whether they are its own."""
    cfg = cfg or settings()
    o = (own if own is not None else own_limits()).get(name)
    if not o:
        return {"cpu": cfg["cpu"], "mem": cfg["mem"], "own": False, "off": False}
    if o.get("off"):
        return {"cpu": None, "mem": None, "own": True, "off": True}
    return {"cpu": o.get("cpu") or cfg["cpu"], "mem": o.get("mem") or cfg["mem"], "own": True, "off": False,
            "own_cpu": o.get("cpu") is not None, "own_mem": o.get("mem") is not None}


def _run(*args, timeout=90):
    r = subprocess.run([SUDO, "-n", HELPER, *args], capture_output=True, text=True, errors="replace", timeout=timeout, env=ENV,
                       stdin=subprocess.DEVNULL)
    if r.returncode != 0:
        raise RuntimeError(((r.stderr or r.stdout).strip() or "the Docker helper failed")[:300])
    return json.loads(r.stdout)


def _ncpu():
    try:
        import psutil
        return max(1, psutil.cpu_count() or 1)
    except Exception:
        return 1


def _when(iso):
    """Docker's time (2026-12-02T17:29:00.123456789Z) as a Unix time, or 0 (Docker's 0001-01-01 means never)."""
    m = re.match(r"^(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)", iso or "")
    if not m or iso.startswith("0001"):
        return 0
    try:
        return int(datetime.strptime(m.group(1), "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone.utc).timestamp())
    except ValueError:
        return 0


def sample(now=None, cfg=None):
    """One look at Docker; updates the memory that alerts() reads. Never raises."""
    now = now or time.time()
    cfg = cfg or settings()
    try:
        h = _run("health", timeout=90)
    except Exception as e:
        with _lock:
            _mem.update(sampled=int(now), ok=False, error=str(e)[:300])
        return
    cs = h.get("containers", []) if h.get("running") else []
    jobs = {n: j for n, j in (h.get("jobs") or {}).items() if isinstance(j, dict) and NAME.fullmatch(str(n))}   # 7.9.29
    svcs = {s["name"]: s for s in (h.get("services") or []) if isinstance(s, dict) and s.get("name")}
    for c in cs:                                     # 7.9.18: systemd's restarts of a service count as the container's own
        sv = svcs.get(c.get("name"))
        if sv:
            c["restarts"] = (c.get("restarts") or 0) + (sv.get("restarts") or 0)
            c["service"] = sv.get("unit", "")
    stats = {}
    own = own_limits()
    if any(c.get("status") == "running" for c in cs):  # 7.9.23: also for the resource history, with the alerts off
        try:
            stats = _run("stats", timeout=60).get("stats", {})
        except Exception:
            stats = {}
        try:
            import containerhistory, psutil
            containerhistory.record(now, cs, stats, _ncpu(), psutil.virtual_memory().total)
        except Exception:
            pass
    with _lock:
        names = {c["name"] for c in cs} | set(svcs)
        for key in ("restarts", "over", "oom"):
            for n in [n for n in _mem[key] if n not in names]:      # removed containers are forgotten
                del _mem[key][n]
        for c in cs:
            n = c["name"]
            old = _mem["restarts"].get(n, [])               # the last count from before the window stays, as the starting point
            hist = [x for x in old if now - x[0] > LOOP_WINDOW][-1:] + [x for x in old if now - x[0] <= LOOP_WINDOW]
            if not hist or hist[-1][1] != c.get("restarts", 0):
                hist.append((now, c.get("restarts", 0)))
            _mem["restarts"][n] = hist
            if c.get("oom_killed"):
                _mem["oom"][n] = now
            elif n in _mem["oom"] and now - _mem["oom"][n] > OOM_KEEP:
                del _mem["oom"][n]
            st = stats.get(c["id"]) or {}
            o = _mem["over"].setdefault(n, {})
            cpu = st.get("cpu")
            cpu = cpu / _ncpu() if isinstance(cpu, (int, float)) else None
            lims = limits_for(n, cfg, own)                  # 7.9.61: its own limits, or none
            for k, v, lim in (("cpu", cpu, lims["cpu"]), ("mem", st.get("mem_pct"), lims["mem"])):
                if lim is not None and c.get("status") == "running" and isinstance(v, (int, float)) and v >= lim:
                    o.setdefault(k, now)
                    o[k + "_now"] = round(v, 1)
                else:
                    o.pop(k, None)
                    o.pop(k + "_now", None)
        have = {c["name"] for c in cs}
        for n, sv in svcs.items():                   # a service between two containers, or given up on: its count still moves
            if n in have:
                continue
            old = _mem["restarts"].get(n, [])
            hist = [x for x in old if now - x[0] > LOOP_WINDOW][-1:] + [x for x in old if now - x[0] <= LOOP_WINDOW]
            if not hist or hist[-1][1] != sv.get("restarts", 0):
                hist.append((now, sv.get("restarts", 0)))
            _mem["restarts"][n] = hist
        _mem.update(sampled=int(now), ok=True, error="", containers=cs, stats=stats, ncpu=_ncpu(),
                    services=[sv for n, sv in svcs.items() if n not in have], jobs=jobs)


def job_units():
    """7.9.29: the systemd units of the containers on a schedule; alerts.py does not report them as failed units."""
    with _lock:
        return {j.get("unit") for j in (_mem.get("jobs") or {}).values() if j.get("unit")}


def _pseudo(unit):
    return hashlib.sha256(("adminpanel-service:" + unit).encode()).hexdigest()


OUTPUT_LINES = 20                                     # 7.9.40: the last lines of a failed run, in the alert email


def job_output(alert, limit=OUTPUT_LINES):
    """7.9.40: the last lines a failed job's last run wrote, for the alert email, as the Runs tab shows them: what the
    container wrote, or systemd's own lines when it wrote nothing. [] when they cannot be read (the email still goes)."""
    cid = alert.get("job_id") or ""
    if not str(alert.get("id", "")).startswith("ctr-job:") or not re.fullmatch(r"[0-9a-f]{64}", cid):
        return []
    try:
        import containers
        runs = json.loads(containers.run("runs", cid, timeout=100).stdout).get("runs") or []
        last = next((r for r in runs if r.get("status") in ("failed", "ok", "unknown")), None)
        if not last or last.get("status") != "failed" or not re.fullmatch(r"[0-9a-f]{32}", str(last.get("run", ""))):
            return []
        lines = json.loads(containers.run("runlog", cid, last["run"], timeout=100).stdout).get("lines") or []
    except Exception:
        return []
    own = [x for x in lines if isinstance(x, dict) and not x.get("systemd")]
    pick = own or [x for x in lines if isinstance(x, dict)]
    return [_clean(str(x.get("text", "")))[:300] for x in pick[-limit:]]


def _clean(t):
    """One line of plain text: no terminal colours or other control characters."""
    t = re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", t)
    return "".join(ch if ch.isprintable() else " " for ch in t).rstrip()


def _link(c):
    return "/container.html?id=" + c["id"]


def findings(now=None, cfg=None):
    """Everything wrong now, muted ones marked (alerts.py leaves those out of the messages)."""
    now = now or time.time()
    cfg = cfg or settings()
    if not cfg["enabled"]:
        return []
    own = own_limits()
    out = []
    with _lock:
        cs, restarts, over, oom = list(_mem["containers"]), dict(_mem["restarts"]), dict(_mem["over"]), dict(_mem["oom"])
        lone = list(_mem.get("services") or [])
        jobs = dict(_mem.get("jobs") or {})
    ids = {c["name"]: c["id"] for c in cs}
    for n, j in sorted(jobs.items()):                 # 7.9.29: a job is judged by its last run
        if j.get("last_ok") is not False or j.get("running") or j.get("retry_at"):
            continue                                  # 7.9.34: a booked retry is not a failure yet
        code = j.get("exit_code")
        timed = j.get("timed_out") and j.get("timeout")
        cid = ids.get(n) or _pseudo(j.get("unit") or f"ap-{n}.service")
        out.append({"kind": "container-health", "container": n, "muted": n in cfg["muted"], "link": f"/container.html?id={cid}#runs",
                    "job_id": cid,                    # 7.9.40: for its output in the email (job_output)
                    "id": "ctr-job:" + n, "severity": "warning", "title": f"The job {n} failed its last run" + (f" (stopped after its time limit of {j['timeout']} minutes)" if timed
                                                                                  else f" (code {code})" if code else ""),
                    "detail": f"Its run at {j.get('last') or 'its last time'} did not end well" +
                              (f", after {j['retries'] + 1} tries" if j.get("retries") else "") + ". The Runs tab on its page shows each run and what it wrote." +
                              (f" It runs again {j['next']}." if j.get("next") else "")})
    for c in cs:
        n = c["name"]
        if n in jobs:                                 # 7.9.29: stopped between runs is normal; a failed run is reported above
            continue
        base = {"kind": "container-health", "container": n, "link": _link(c), "muted": n in cfg["muted"]}
        hist = restarts.get(n, [])
        grew = (hist[-1][1] - hist[0][1]) if len(hist) > 1 else 0
        code = c.get("exit_code")
        if c.get("restarting") or c.get("status") == "restarting" or grew >= LOOP_COUNT:
            how = f"It restarted {grew} times in the last 15 minutes" if grew >= LOOP_COUNT else "Docker is starting it again"
            out.append({**base, "id": "ctr-restarting:" + n, "severity": "critical", "title": f"{n} keeps restarting",
                        "detail": how + (f"; it last ended with code {code}." if code not in (None, 0) else ".") + " Its log says why."})
        if n in oom or c.get("oom_killed"):
            out.append({**base, "id": "ctr-oom:" + n, "severity": "critical", "title": f"{n} ran out of memory",
                        "detail": "Its main process was stopped for using all the memory it may use. Give it a higher memory limit, or more memory to this server."})
        elif c.get("status") == "exited" and code not in QUIET_CODES and code is not None and now - _when(c.get("finished")) <= EXITED_KEEP:
            out.append({**base, "id": "ctr-exited:" + n, "severity": "warning", "title": f"{n} stopped with an error (code {code})",
                        "detail": "It is not running. Its log says why; start it again on its page."})
        if c.get("status") == "running" and c.get("health") == "unhealthy":
            msg = (c.get("health_output") or "").splitlines()
            out.append({**base, "id": "ctr-unhealthy:" + n, "severity": "critical", "title": f"{n} is unhealthy",
                        "detail": f"Its own health check failed {c.get('failing_streak') or 'several'} times in a row" + (f": {msg[-1][:150]}" if msg else ".")})
        o = over.get(n) or {}
        lims = limits_for(n, cfg, own)
        graphs = {"link": "/dashboard.html?" + urlencode({"rng": "6h", "focus": n}) + "#ccpu"}   # 7.9.61: its graphs
        if "cpu" in o and lims["cpu"] is not None and now - o["cpu"] >= cfg["cpu_minutes"] * 60:
            whose = "its own limit of " if lims.get("own_cpu") else ""
            out.append({**base, **graphs, "id": "ctr-cpu:" + n, "severity": "warning", "title": f"{n} uses {o['cpu_now']:.0f}% of the CPU",
                        "detail": f"Over {whose}{lims['cpu']}% of this server's CPU for {int((now - o['cpu']) // 60)} minutes. A CPU limit on its page keeps it from slowing everything else."})
        if "mem" in o and lims["mem"] is not None and now - o["mem"] >= cfg["mem_minutes"] * 60:
            lim = "its memory limit" if c.get("memory_limit") else "this server's memory"
            whose = "its own limit of " if lims.get("own_mem") else ""
            out.append({**base, **graphs, "id": "ctr-mem:" + n, "severity": "warning", "title": f"{n} uses {o['mem_now']:.0f}% of {lim}",
                        "detail": f"Over {whose}{lims['mem']}% for {int((now - o['mem']) // 60)} minutes. Near the limit, it is stopped for running out of memory."})
    for sv in lone:                                   # 7.9.18: services with no container now
        n, unit = sv["name"], sv.get("unit", "")
        if n in jobs:                                 # 7.9.29: a job between runs, or after a failed run (reported above)
            continue
        base = {"kind": "container-health", "container": n, "link": "/containers.html", "muted": n in cfg["muted"]}
        hist = restarts.get(n, [])
        grew = (hist[-1][1] - hist[0][1]) if len(hist) > 1 else 0
        code = sv.get("exit_code")
        if sv.get("active") == "failed":
            out.append({**base, "id": "ctr-svcfailed:" + n, "severity": "critical", "title": f"{n} is down: its service failed",
                        "detail": f"systemd stopped trying to start {unit}" + (f" (it last ended with code {code})" if code else "") +
                                  f". Its log says why: sudo journalctl -u {unit} -n 50. Start it again on the Containers page."})
        elif sv.get("sub") == "auto-restart" or grew >= LOOP_COUNT:
            out.append({**base, "id": "ctr-restarting:" + n, "severity": "critical", "title": f"{n} keeps restarting",
                        "detail": (f"systemd restarted it {grew} times in the last 15 minutes" if grew >= LOOP_COUNT else f"systemd is about to start {unit} again") +
                                  (f"; it last ended with code {code}." if code else ".") + f" Its log says why: sudo journalctl -u {unit} -n 50."})
    return out


def alerts():
    """For alerts.py."""
    try:
        return findings()
    except Exception:
        return []


def watcher():
    time.sleep(45)
    while True:
        try:
            sample()                           # 7.9.23: always, for the resource history; findings() heeds "enabled"
        except Exception:                      # keep the loop alive whatever happens
            pass
        time.sleep(EVERY)


def start_watcher():
    threading.Thread(target=watcher, name="container-health", daemon=True).start()


@router.get("")
def current(user: str = Depends(current_user)):
    cfg = settings()
    with _lock:
        m = {k: _mem[k] for k in ("sampled", "ok", "error")}
    return {"settings": cfg, "findings": findings(cfg=cfg), **m}


class Settings(BaseModel):
    enabled: bool
    cpu: int = Field(ge=10, le=100)
    cpu_minutes: int = Field(ge=1, le=240)
    mem: int = Field(ge=10, le=100)
    mem_minutes: int = Field(ge=1, le=240)
    muted: List[str] = Field(default_factory=list, max_length=200)


@router.put("/settings")
def save(body: Settings, request: Request, user: str = Depends(current_user)):
    muted = sorted(set(body.muted))
    if any(not NAME.match(n) for n in muted):
        raise HTTPException(400, "Not a container name in the muted list")
    cfg = {**body.model_dump(), "muted": muted}
    store["cfg"] = cfg
    audit(user, request.client.host, "container_alert_settings", enabled=cfg["enabled"], cpu=cfg["cpu"], cpu_minutes=cfg["cpu_minutes"],
          mem=cfg["mem"], mem_minutes=cfg["mem_minutes"], muted=len(muted))
    if cfg["enabled"]:
        threading.Thread(target=sample, daemon=True).start()
    return cfg


# ---- 7.9.61: a container's own limits, set on the Dashboard ----

@router.get("/limits")
def limits_get(user: str = Depends(current_user)):
    """Every container's limits, for the Dashboard: [{name, cpu, mem, own, off, mem_base, running}], the defaults, and
    the number of processors (the graphs show CPU as % of one processor; the limits are % of all of them)."""
    cfg = settings()
    own = own_limits()
    with _lock:
        cs = list(_mem["containers"])
        ncpu = _mem.get("ncpu") or _ncpu()
    try:
        import psutil
        total = psutil.virtual_memory().total
    except Exception:
        total = 0
    seen, out = set(), []
    for c in cs:
        n = c.get("name")
        if not n or n in seen:
            continue
        seen.add(n)
        out.append({"name": n, **limits_for(n, cfg, own), "running": c.get("status") == "running",
                    "mem_base": c.get("memory_limit") or total})
    for n in sorted(set(own) - seen):            # limits kept for a container that is not there now
        out.append({"name": n, **limits_for(n, cfg, own), "running": False, "mem_base": total})
    return {"enabled": cfg["enabled"], "defaults": {k: cfg[k] for k in ("cpu", "cpu_minutes", "mem", "mem_minutes")},
            "ncpu": ncpu, "containers": out}


class Limits(BaseModel):
    cpu: Optional[int] = Field(default=None, ge=10, le=100)    # None: the default
    mem: Optional[int] = Field(default=None, ge=10, le=100)
    off: bool = False                                           # no CPU or memory alerts for it at all


def _name(name):
    if not NAME.match(name or ""):
        raise HTTPException(400, "Not a container name")
    return name


@router.put("/limits/{name}")
def limits_put(name: str, body: Limits, request: Request, user: str = Depends(current_user)):
    _name(name)
    own = own_limits()
    if name not in own and len(own) >= MAX_LIMITS:
        raise HTTPException(400, f"At most {MAX_LIMITS} containers can have limits of their own")
    v = {"cpu": None if body.off else body.cpu, "mem": None if body.off else body.mem, "off": body.off}
    if v == {"cpu": None, "mem": None, "off": False}:
        own.pop(name, None)                     # nothing of its own: the defaults
    else:
        own[name] = v
    store["limits"] = own
    audit(user, request.client.host, "container_alert_limits", container=name, **v)
    return {"name": name, **limits_for(name, own=own)}


@router.delete("/limits/{name}")
def limits_delete(name: str, request: Request, user: str = Depends(current_user)):
    _name(name)
    own = own_limits()
    if own.pop(name, None) is not None:
        store["limits"] = own
        audit(user, request.client.host, "container_alert_limits", container=name, cleared=True)
    return {"name": name, **limits_for(name, own=own)}
