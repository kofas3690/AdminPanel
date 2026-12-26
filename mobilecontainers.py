"""Docker containers on the phone (6.79.0): /api/mobile/v1/containers (contract section 35).

Anyone who may view sees the containers (with their app logos and, when asked, live CPU and memory), one container's
details and its log. Starting, stopping and restarting (capability `container_actions`: operators and administrators
on a full phone, the same as the Containers page) need an Idempotency-Key and go in the audit log with the phone.
Nothing else that Docker can do is offered on the phone: no new containers, no removal, no console, no recreate, and
no values of environment variables (names only), since a value can be a password whose name does not give it away.

7.9.27: a container's resource history (the web's History tab, 7.9.23) at GET /containers/{id}/history?rng=1h|6h|24h|7d,
and its schedule (7.9.24): `schedule` in the list and the details (when it runs, next, last, how the last run ended), and
POST /containers/{id}/schedule to change or end it, and (7.9.37) POST /containers/{id}/joblimits for its time limit and retries (capability `container_schedule`: administrators on a full phone, as
on the web; with an Idempotency-Key, in the audit log with the phone).

7.9.28: Recreate on the phone (capability `container_recreate`: administrators on a full phone, as on the web). POST
/containers/{id}/recreate downloads the newest version of its image and makes the container again with the same settings,
as the web's Recreate (6.77.0): a job the phone follows at /containers/jobs/{job}, whose result is the new container's id.
A container of a Compose project is refused (its stack's Update does that), as the helper would.

7.9.30: the runs of a container on a schedule (the web's Runs tab, 7.9.29), for anyone who may view: GET
/containers/{id}/runs (the last 50 in 31 days, from its service's journal) and GET /containers/{id}/runs/{run} (what that
run wrote, the last 500 lines, each cut to 500 characters, so a phone is never sent megabytes).

7.9.33: Update all (capability `container_update_all`: administrators on a full phone). POST /containers/update-all starts
the automatic update's run (autoupdate.py) for every container and stack with a newer image, one after another, each
watched and rolled back if it does not stay up; GET /containers/update-all is its progress."""
import json, re, threading, time
from typing import Literal
from fastapi import Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from auth import current_user
from audit import audit
from mobileapi import router, reply, require, idempotent
import containers

ID = r"^[0-9a-f]{64}$"
TAILS = ("100", "300", "1000")
MAX_LINES = 1000


def _docker(*args, timeout=60):
    """The helper's JSON answer; Docker missing or stopped is an answer, not an error."""
    try:
        return json.loads(containers.run(*args, timeout=timeout).stdout)
    except ValueError:
        raise HTTPException(502, "The Docker helper returned something unexpected")


def _vpn():
    """6.82.0: {port: "address:port"} for the ports passed on from Quick VPN (vpnports.py), or {}."""
    try:
        import vpnports
        v = vpnports.info()
        return {p["port"]: f"{v['address']}:{p['port']}" for p in v.get("ports", []) if v.get("vpn") and p.get("active")}
    except Exception:
        return {}


def _vpn_of(ports_text, vpn):
    """The VPN addresses of a row's ports that are published on 127.0.0.1 and passed on from the VPN."""
    import re
    return sorted({vpn[int(m)] for m in re.findall(r"127\.0\.0\.1:(\d+)->", ports_text or "") if int(m) in vpn})


_PORT_RE = None


def open_links(ports, image="", vpn=None):
    """7.9.25: what the phone's Open buttons need, as the web panel's (theme.js apOpenLinks): one entry per published
    TCP port, [{"port", "host", "scheme", "vpn"}]. host "" means the address the phone reaches the panel with (a port
    published on all addresses); a port on 127.0.0.1 is left out unless Quick VPN passes it on, then host is the VPN
    address. https for container ports 443, 8443 and 9443 (not code-server's 8443, which is plain http). [ports] is
    Docker's text ("0.0.0.0:3001->3001/tcp, ...") or the details' list of {container, host_ip, host_port}."""
    import re
    global _PORT_RE
    _PORT_RE = _PORT_RE or re.compile(r"^(?:\[?([0-9a-fA-F:.]*)\]?:)?(\d+)(?:-\d+)?->(\d+)(?:-\d+)?/tcp$")
    vpn = vpn or {}
    items = []
    if isinstance(ports, str):
        for part in ports.split(","):
            m = _PORT_RE.match(part.strip())
            if m:
                items.append((m.group(1) or "", int(m.group(2)), int(m.group(3))))
    else:
        for p in ports or []:
            m = re.fullmatch(r"(\d+)/tcp", str(p.get("container") or ""))
            hp = str(p.get("host_port") or "")
            if m and hp.isdigit():
                items.append((str(p.get("host_ip") or ""), int(hp), int(m.group(1))))
    plain8443 = bool(re.search(r"code-server|openvscode", image or "", re.I))
    out, seen = [], set()
    for ip, host, inner in items:
        on_vpn = False
        if ip.startswith("127.") or ip == "::1":
            if host not in vpn:
                continue
            ip, on_vpn = vpn[host].rsplit(":", 1)[0], True
        elif ip in ("0.0.0.0", "::"):                 # nosec B104: reads the address Docker published a port on, binds nothing
            ip = ""
        if host in seen or not 0 < host < 65536:
            continue
        seen.add(host)
        https = inner in (443, 8443, 9443) and not (inner == 8443 and plain8443)
        out.append({"port": host, "host": ip, "scheme": "https" if https else "http", "vpn": on_vpn or ip.startswith(("10.", "100."))})
    return out[:20]


def _sched(x):
    """7.9.27: a schedule (7.9.24) as the phone gets it, or None. Times are systemd's own words, e.g. "Mon 2026-12-14 03:00:00 UTC"."""
    if not isinstance(x, dict) or not x.get("calendar"):
        return None
    words = lambda v: "" if str(v or "") in ("", "n/a", "0") else str(v)[:60]
    return {"calendar": str(x.get("calendar"))[:100], "next": words(x.get("next")), "last": words(x.get("last")),
            "last_ok": x.get("last_ok") if isinstance(x.get("last_ok"), bool) else None, "running": bool(x.get("running")),
            "on": bool(x.get("on")), "exit_code": x.get("exit_code") if isinstance(x.get("exit_code"), int) else None,
            # 7.9.37: the time limit and retries (7.9.34): minutes, tries, minutes between; 0 and 0 for none
            "timeout": _bound(x.get("timeout"), 1440), "retries": _bound(x.get("retries"), 3),
            "retry_wait": _bound(x.get("retry_wait"), 120) if _bound(x.get("retries"), 3) else 0,
            "timed_out": x.get("timed_out") is True, "retry_at": words(x.get("retry_at"))}


def _bound(v, hi):
    return v if isinstance(v, int) and not isinstance(v, bool) and 0 <= v <= hi else 0


def _row(c, s):
    out = {"id": c["id"], "name": c.get("name", ""), "image": c.get("image", ""), "state": c.get("state", ""), "status": c.get("status", ""),
           "health": c.get("health", ""), "project": c.get("project", ""), "ports": c.get("ports", ""), "icon": c.get("icon"),
           "update": c.get("update", "")}                          # 6.80.0: update, downloaded, current, unknown, pinned, local or empty
    out["schedule"] = _sched(c.get("schedule"))          # 7.9.27
    if s is not None:
        st = s.get(c["id"]) or {}
        out.update(cpu=st.get("cpu"), mem=st.get("mem", ""), mem_pct=st.get("mem_pct"), pids=st.get("pids"))
    return out


@router.get("/containers")
def list_containers(request: Request, user: str = Depends(current_user), stats: int = Query(0, ge=0, le=1)):
    require(request, user, "view")
    d = containers.listing(user)                     # with the logos (containericons, 6.76.0)
    if not d.get("installed") or not d.get("running"):
        return reply(request, {"installed": bool(d.get("installed")), "running": False, "error": str(d.get("error", ""))[:300],
                               "containers": [], "counts": {"running": 0, "stopped": 0, "unhealthy": 0}})
    s = None
    if stats and any(c.get("state") == "running" for c in d.get("containers", [])):
        try:
            s = _docker("stats", timeout=60).get("stats", {})
        except HTTPException:
            s = {}
    rows = [_row(c, s if stats else None) for c in d.get("containers", [])]
    vpn = _vpn()
    for r in rows:
        r["vpn"] = _vpn_of(r["ports"], vpn)               # 6.82.0: e.g. ["10.77.0.130:3001"]
        r["open"] = open_links(r["ports"], r["image"], vpn) if r["state"] == "running" else []   # 7.9.25
    rows.sort(key=lambda x: (x["state"] != "running", x["name"].lower()))
    counts = {"running": sum(1 for x in rows if x["state"] == "running"), "stopped": sum(1 for x in rows if x["state"] != "running"),
              "unhealthy": sum(1 for x in rows if x["health"] == "unhealthy")}
    return reply(request, {"installed": True, "running": True, "error": "", "version": str(d.get("version", ""))[:40], "containers": rows, "counts": counts})


def _valid(cid):
    import re
    if not re.fullmatch(ID, cid or ""):
        raise HTTPException(400, "Not a container id")


def _progress_out():
    import autoupdate
    p = autoupdate.progress()
    if not p:
        return {"on": False, "started": 0}
    done = [{"kind": r.get("kind", ""), "name": r.get("name", ""), "ok": r.get("ok") is True, "rolled_back": r.get("rolled_back") is True,
             "why": str(r.get("why") or "")[:300], "t": r.get("t", 0)} for r in p.get("done", [])]
    return {"on": p.get("on") is True, "all": p.get("all") is True, "by": p.get("by", ""), "started": p.get("started", 0), "ended": p.get("ended", 0),
            "total": p.get("total", 0), "current": p.get("current", ""), "done": done,
            "skipped": [{"name": x.get("name", ""), "why": str(x.get("why") or "")[:200]} for x in p.get("skipped", [])]}


@router.get("/containers/update-all")
def update_all_progress(request: Request, user: str = Depends(current_user)):
    """7.9.33: the progress of the last update run (Update all, or the daily automatic one): {on, all, by, started, ended,
    total, current, done: [{kind, name, ok, rolled_back, why, t}], skipped: [{name, why}]}; {on: false, started: 0} before any."""
    require(request, user, "view")
    return reply(request, _progress_out())


@router.post("/containers/update-all")
def update_all(request: Request, user: str = Depends(current_user)):
    """7.9.33: Update all, now: 202 {...its progress, containers, stacks: what it will update}. 409 while an update run is going on; 400 when no
    container or stack has a newer image in the last check."""
    require(request, user, "container_update_all")
    import autoupdate, imageupdates
    ph = getattr(request.state, "phone", None) or {}
    res = imageupdates.results()
    if not res:
        raise HTTPException(409, "There is no recent check for newer images. Check now first (Containers, on the web), then Update all.")

    def make():
        if autoupdate.progress().get("on"):
            raise HTTPException(409, "An update is going on already. Follow it, or wait until it ends.")
        listing = containers.listing(user).get("containers", [])
        want = autoupdate.everything(res, listing)
        if not (want["containers"] or want["stacks"]):
            raise HTTPException(400, "No container or stack has a newer image.")
        threading.Thread(target=autoupdate.run_once, args=(user, request.client.host, True), daemon=True).start()
        audit(user, request.client.host, "phone_container_update_all", ok=True, containers=len(want["containers"]), stacks=len(want["stacks"]),
              phone=ph.get("id", ""))
        for _ in range(20):                           # the run has its progress within a moment
            if autoupdate.progress().get("on") or autoupdate.progress().get("ended"):
                break
            time.sleep(0.05)
        return 202, {**_progress_out(), "containers": want["containers"], "stacks": want["stacks"]}
    return idempotent(request, user, "container_update_all", {}, make)


@router.get("/containers/versions")
def versions(request: Request, refresh: bool = False, user: str = Depends(current_user)):
    """7.9.107 (contract section 57; before /containers/{cid}, which would take "versions" for an id): newer versions of each container's image (Docker Hub and LinuxServer.io)."""
    require(request, user, "container_recreate")
    import containerversions
    return reply(request, containerversions.check(user, refresh))


@router.get("/containers/{cid}")
def one(cid: str, request: Request, user: str = Depends(current_user)):
    require(request, user, "view")
    _valid(cid)
    c = _docker("inspect", cid, timeout=40)
    try:
        import containericons
        icon = containericons.pick(c.get("image", ""), dict(c.get("labels") or []).get("adminpanel.icon", ""))
    except Exception:
        icon = None
    keep = ("id", "name", "image", "created", "command", "state", "restarts", "restart_policy", "user", "network_mode", "memory_limit", "cpus",
            "compose_project", "ports", "networks", "privileged", "size_rw")
    out = {k: c.get(k) for k in keep}
    out["mounts"] = [{k: m.get(k) for k in ("type", "name", "source", "destination", "rw")} for m in c.get("mounts", [])]
    out["env_names"] = [e[0] for e in c.get("env", [])]           # names only, never values, on the phone
    out["labels"] = len(c.get("labels", []))
    out["icon"] = icon
    vpn = _vpn()                                       # 6.82.0: a port on 127.0.0.1 that Quick VPN passes on
    for p in out.get("ports") or []:
        try:
            hp = int(p.get("host_port") or 0)
        except ValueError:
            hp = 0
        p["vpn"] = vpn.get(hp) if p.get("host_ip") == "127.0.0.1" else None
    out["open"] = open_links(out.get("ports") or [], out.get("image") or "", vpn) if (c.get("state") or {}).get("status") == "running" else []   # 7.9.25
    out["schedule"] = _sched(c.get("schedule"))        # 7.9.27
    rb = c.get("recreate_blocked")                     # 7.9.38: what Recreate would refuse, said before it is pressed
    out["recreate_blocked"] = [str(x)[:120] for x in rb[:10] if isinstance(x, str)] if isinstance(rb, list) else []
    out["update"] = None
    try:
        import imageupdates                            # 6.82.0: what the daily check found for its image
        u = (imageupdates.results().get("containers") or {}).get(out.get("name") or "") or {}
        out["update"] = {k: u.get(k, "") for k in ("status", "ref", "error")} if u else None
    except Exception:
        pass
    return reply(request, out)


@router.get("/containers/{cid}/logs")
def logs(cid: str, request: Request, user: str = Depends(current_user), tail: str = Query("300"), since: int = Query(0, ge=0, lt=10 ** 11)):
    require(request, user, "view")
    _valid(cid)
    if tail not in TAILS:
        raise HTTPException(400, "tail is 100, 300 or 1000")
    import time
    now = int(time.time())
    text = containers.run("logs", cid, tail, *([str(since)] if since else []), timeout=70).stdout
    lines = text.splitlines()
    return reply(request, {"lines": lines[-MAX_LINES:], "truncated": len(lines) > MAX_LINES, "now": now})


LOGO_MAX = 200 * 1024


@router.get("/containers/logo/{name}")
def logo(name: str, request: Request, user: str = Depends(current_user)):
    """An app logo inside the normal envelope, as base64 (like the distribution logo, section 19), so the phone gets it over the
    same pinned connection as everything else: {name, logo: {type: "image/png", data} or null}. Only PNG, at most 200 KB."""
    require(request, user, "view")
    import base64, containericons
    data = None
    if containericons.NAME_RE.match(name or ""):
        try:
            data = containericons._get_png(name)
        except Exception:
            data = None
    ok = data is not None and data.startswith(containericons.PNG) and len(data) <= LOGO_MAX
    return reply(request, {"name": name[:80], "logo": {"type": "image/png", "data": base64.b64encode(data).decode()} if ok else None})


class Action(BaseModel):
    action: Literal["start", "stop", "restart"]


@router.post("/containers/{cid}/action")
def action(cid: str, body: Action, request: Request, user: str = Depends(current_user)):
    require(request, user, "container_actions")
    _valid(cid)
    ph = getattr(request.state, "phone", None) or {}
    names = {c["id"]: c.get("name", "") for c in containers.listing(user).get("containers", [])}
    if cid not in names:
        raise HTTPException(404, "Docker has no such container")

    def make():
        try:
            containers.run(body.action, cid, timeout=100)
        except HTTPException as e:
            audit(user, request.client.host, "container_" + body.action, target=names[cid][:100], ok=False, phone=ph.get("id", ""), error=str(e.detail)[:200])
            raise
        audit(user, request.client.host, "container_" + body.action, target=names[cid][:100], ok=True, phone=ph.get("id", ""))
        d = containers.listing(user)
        now = next((c for c in d.get("containers", []) if c["id"] == cid), None)
        return 200, {"action": body.action, "container": _row(now, None) if now else None}
    return idempotent(request, user, "container_action:" + cid, body.model_dump(), make)


def _name_of(user, cid):
    name = next((c.get("name", "") for c in containers.listing(user).get("containers", []) if c["id"] == cid), "")
    if not name:
        raise HTTPException(404, "Docker has no such container")
    return name


@router.get("/containers/{cid}/history")
def history(cid: str, request: Request, user: str = Depends(current_user), rng: str = Query("1h")):
    """7.9.27: the History tab's numbers: {name, range, step, points: [{t, cpu, mem, rx, tx}], mem_limit, peak: {cpu, mem}}.
    cpu is a percentage of the whole machine, mem bytes, rx and tx bytes a second; a missing value is null (a gap)."""
    require(request, user, "view")
    _valid(cid)
    import containerhistory
    if rng not in containerhistory.RANGES:
        raise HTTPException(400, "rng is 1h, 6h, 24h or 7d")
    name = _name_of(user, cid)
    if not containerhistory.NAME_RE.fullmatch(name):
        raise HTTPException(400, "Invalid container name")
    out = containerhistory.series(name, containerhistory.RANGES[rng])
    return reply(request, {"name": name, "range": rng, **out})


class ScheduleBody(BaseModel):
    schedule: str = Field(max_length=100, pattern=r"^([A-Za-z0-9*:,./~ -]{1,100}|off)$")   # a systemd calendar time, or off


@router.post("/containers/{cid}/schedule")
def set_schedule(cid: str, body: ScheduleBody, request: Request, user: str = Depends(current_user)):
    """7.9.27: change when a scheduled container runs, or end its schedule ("off"; the container stays), as Change schedule
    on the web. systemd itself checks the time. Answers {schedule: the new one or null, container: its row}."""
    require(request, user, "container_schedule")
    _valid(cid)
    ph = getattr(request.state, "phone", None) or {}
    name = _name_of(user, cid)

    def make():
        try:
            containers.run("schedule", cid, body.schedule.strip(), timeout=90)
        except HTTPException as e:
            audit(user, request.client.host, "container_schedule", target=name[:100], ok=False, schedule=body.schedule, phone=ph.get("id", ""),
                  error=str(e.detail)[:200])
            raise
        audit(user, request.client.host, "container_schedule", target=name[:100], ok=True, schedule=body.schedule, phone=ph.get("id", ""))
        now = next((c for c in containers.listing(user).get("containers", []) if c["id"] == cid), None)
        return 200, {"schedule": _sched((now or {}).get("schedule")), "container": _row(now, None) if now else None}
    return idempotent(request, user, "container_schedule:" + cid, body.model_dump(), make)


class LimitsBody(BaseModel):
    timeout: int = Field(0, ge=0, le=1440)          # minutes; 0: no time limit
    retries: int = Field(0, ge=0, le=3)             # tries after a failed run
    retry_wait: int = Field(5, ge=1, le=120)        # minutes between tries


@router.post("/containers/{cid}/joblimits")
def set_limits(cid: str, body: LimitsBody, request: Request, user: str = Depends(current_user)):
    """7.9.37: a scheduled container's time limit and retries (7.9.34's Time limit and retries), for those who may change
    its schedule (container_schedule). Answers {schedule, container} as POST /schedule does."""
    require(request, user, "container_schedule")
    _valid(cid)
    ph = getattr(request.state, "phone", None) or {}
    now = next((c for c in containers.listing(user).get("containers", []) if c["id"] == cid), None)
    if not now:
        raise HTTPException(404, "Docker has no such container")
    name = now.get("name", "")
    if not _sched(now.get("schedule")):
        raise HTTPException(400, f"{name} does not run on a schedule; a time limit and retries are for jobs on a schedule")
    wait = body.retry_wait if body.retries else 5

    def make():
        try:
            containers.run("joblimits", cid, str(body.timeout), str(body.retries), str(wait), timeout=90)
        except HTTPException as e:
            audit(user, request.client.host, "container_joblimits", target=name[:100], ok=False, phone=ph.get("id", ""), error=str(e.detail)[:200])
            raise
        audit(user, request.client.host, "container_joblimits", target=name[:100], ok=True, timeout=body.timeout, retries=body.retries,
              retry_wait=wait, phone=ph.get("id", ""))
        after = next((c for c in containers.listing(user).get("containers", []) if c["id"] == cid), None)
        return 200, {"schedule": _sched((after or {}).get("schedule")), "container": _row(after, None) if after else None}
    return idempotent(request, user, "container_joblimits:" + cid, body.model_dump(), make)


@router.post("/containers/{cid}/recreate")
def recreate(cid: str, request: Request, user: str = Depends(current_user)):
    """7.9.28: the web's Recreate, as a job: 202 {job}. If its image has no newer version, nothing changes (result.unchanged)."""
    require(request, user, "container_recreate")
    _valid(cid)
    ph = getattr(request.state, "phone", None) or {}
    row = next((c for c in containers.listing(user).get("containers", []) if c["id"] == cid), None)
    if not row:
        raise HTTPException(404, "Docker has no such container")
    if row.get("project"):
        raise HTTPException(409, f"{row['name']} belongs to the stack {row['project']}: update the stack instead (Stacks, Update).")

    def make():
        j = containers._new_job("recreate", "Recreate " + row["name"], user)
        threading.Thread(target=containers._recreate_worker, args=(j, cid, row["name"], request.client.host), daemon=True).start()
        audit(user, request.client.host, "phone_container_recreate", target=row["name"][:100], ok=True, phone=ph.get("id", ""))
        return 202, {"job": j["id"]}
    return idempotent(request, user, "container_recreate:" + cid, {"id": cid}, make)


class VersionAsk(BaseModel):
    tag: str = Field(pattern=r"^[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}$")


@router.post("/containers/{cid}/version")
def change_version(cid: str, body: VersionAsk, request: Request, user: str = Depends(current_user)):
    """7.9.107: Change version, as a job followed with /containers/jobs/{id}: the container is made again on that tag with the
    same settings, watched for a minute and put back if it does not stay up."""
    require(request, user, "container_recreate")
    _valid(cid)
    ph = getattr(request.state, "phone", None) or {}
    import containerversions

    def make():
        j, name = containerversions.start(cid, body.tag, user, request.client.host)
        audit(user, request.client.host, "phone_container_version", target=name[:100], tag=body.tag, ok=True, phone=ph.get("id", ""))
        return 202, {"job": j["id"]}
    return idempotent(request, user, "container_version:" + cid, {"id": cid, "tag": body.tag}, make)


@router.get("/containers/jobs/{jid}")
def recreate_job(jid: str, request: Request, user: str = Depends(current_user)):
    """7.9.28: a Recreate: status running, done or failed, the last 40 lines, and when done {id: the new container's id,
    unchanged: true when there was no newer image}."""
    require(request, user, "container_recreate")
    j = containers.JOBS.get(jid) if len(jid) <= 32 else None
    if not j or j.get("kind") != "recreate":
        raise HTTPException(404, "No such job (the panel may have restarted)")
    res = j.get("result") if isinstance(j.get("result"), dict) else None
    return reply(request, {"id": j["id"], "title": j["title"], "status": j["status"], "lines": list(j["lines"])[-40:], "error": j["error"],
                           "started": j["started"], "ended": j["ended"],
                           "result": {"id": str(res.get("id", "")), "unchanged": res.get("unchanged") is True} if res else None})


RUN_RE = re.compile(r"^[0-9a-f]{32}$")
PHONE_RUN_LINES = 500


def _helper_json(*args):
    try:
        return json.loads(containers.run(*args, timeout=100).stdout)
    except ValueError:
        raise HTTPException(500, "The Docker helper returned something unexpected")


@router.get("/containers/{cid}/runs")
def job_runs(cid: str, request: Request, user: str = Depends(current_user)):
    """7.9.30: {name, runs: [{run, start, end, seconds, status, exit_code, signal, reason, lines}]}, newest first. status is
    running, ok, failed or unknown. A 400 for a container that does not run on a schedule."""
    require(request, user, "view")
    _valid(cid)
    d = _helper_json("runs", cid)
    return reply(request, {"name": d.get("name", ""), "runs": d.get("runs", [])[:50]})


@router.get("/containers/{cid}/runs/{run}")
def job_runlog(cid: str, run: str, request: Request, user: str = Depends(current_user)):
    """7.9.30: {name, run (its row, or null), lines: [{t, text, systemd}], cut}: the last 500 lines of that run; cut counts
    the lines left out before them."""
    require(request, user, "view")
    _valid(cid)
    if not RUN_RE.fullmatch(run):
        raise HTTPException(400, "Not a run")
    d = _helper_json("runlog", cid, run)
    lines = [{"t": x.get("t", 0), "text": str(x.get("text", ""))[:500], "systemd": x.get("systemd") is True} for x in d.get("lines", [])]
    keep = lines[-PHONE_RUN_LINES:]
    return reply(request, {"name": d.get("name", ""), "run": d.get("run"), "lines": keep, "cut": int(d.get("cut") or 0) + len(lines) - len(keep)})

