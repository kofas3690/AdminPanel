"""Copy the backups to another server (6.99.0): /api/backup/offsite, the section of the Backups page.

The root helper `adminpanel-offsite` holds the key, the trusted host key and the settings, and runs rsync over SSH. This
module adds the routes, a copy as a job (followed at /api/containers/jobs/ID, like the container backups), a watcher that
copies once a day at the hour chosen, and the alerts: a copy that failed, and no good copy for two days while it is on.
Administrators only (roles.ADMIN_ONLY): it holds a key that logs in to another server. Every change and run is audited.

7.1.0: getting a backup back. A second key, the restore key, is made only when needed; the other server accepts it with
`rrsync -ro` (read only), so the copy key stays write-only. /remote lists what is there, /fetch brings one back as a job
(kind "offsite-fetch") into the backup place, where the usual Restore puts it back. A restore key kept for over a day is an
alert, as its line on the other server should be removed again."""
import json, re, subprocess, threading, time
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from auth import current_user
from audit import audit
import containers

router = APIRouter(prefix="/api/backup/offsite")
SUDO = "/usr/bin/sudo"
HELPER = "/usr/local/sbin/adminpanel-offsite"
ENV = {"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LC_ALL": "C"}
STALE = 2 * 86400 + 3600              # no good copy for this long while it is on: an alert
RKEY_OLD = 86400                      # a restore key kept this long: an alert
NAME_RE = r"^(adminpanel-backup-[0-9][0-9A-Za-z_.-]{0,80}|adminpanel-ctr--[A-Za-z0-9_.-]{1,200})\.tar\.gz$"
_run = {"on": False}
_lock = threading.Lock()


def helper(*args, stdin=None, timeout=120):
    try:
        r = subprocess.run([SUDO, "-n", HELPER, *args], input=stdin, capture_output=True, text=True, errors="replace", timeout=timeout, env=ENV,
                           **({} if stdin is not None else {"stdin": subprocess.DEVNULL}))
    except subprocess.TimeoutExpired:
        raise HTTPException(504, "The other server took too long to answer")
    if r.returncode != 0:
        raise HTTPException(400, ((r.stderr or r.stdout).strip() or "The copy helper failed")[:400])
    try:
        return json.loads(r.stdout)
    except ValueError:
        raise HTTPException(500, "The copy helper returned something unexpected")


@router.get("")
def status(user: str = Depends(current_user)):
    d = helper("status")
    d["running"] = d.get("running") or _run["on"]
    return d


class Settings(BaseModel):
    enabled: bool = False
    host: str = Field("", max_length=253)
    port: int = Field(22, ge=1, le=65535)
    user: str = Field("", max_length=32)
    path: str = Field("", max_length=200)
    hour: int = Field(4, ge=0, le=23)
    mirror: bool = True
    bwlimit_kb: int = Field(0, ge=0, le=10_000_000)
    rrsync: bool = True


@router.put("")
def save(body: Settings, request: Request, user: str = Depends(current_user)):
    v = body.model_dump()
    v["host"], v["user"], v["path"] = v["host"].strip(), v["user"].strip(), v["path"].strip()
    try:
        d = helper("set", stdin=json.dumps(v))
    except HTTPException as e:
        audit(user, request.client.host, "offsite_settings", ok=False, error=str(e.detail)[:200])
        raise
    audit(user, request.client.host, "offsite_settings", ok=True, enabled=d.get("enabled"), host=d.get("host"), port=d.get("port"),
          remote_user=d.get("user"), path=d.get("path"), hour=d.get("hour"), mirror=d.get("mirror"))
    return d


class Scan(BaseModel):
    host: str = Field(min_length=1, max_length=253)
    port: int = Field(22, ge=1, le=65535)


@router.post("/scan")
def scan(body: Scan, user: str = Depends(current_user)):
    return helper("scan", body.host.strip(), str(body.port), timeout=90)


class Trust(BaseModel):
    fingerprint: str = Field(pattern=r"^SHA256:[A-Za-z0-9+/]{43}$")


@router.post("/trust")
def trust(body: Trust, request: Request, user: str = Depends(current_user)):
    c = helper("status")["config"]
    try:
        d = helper("trust", c["host"], str(c["port"]), body.fingerprint, timeout=90)
    except HTTPException as e:
        audit(user, request.client.host, "offsite_trust", target=f"{c['host']}:{c['port']}", ok=False, error=str(e.detail)[:200])
        raise
    audit(user, request.client.host, "offsite_trust", target=f"{c['host']}:{c['port']}", ok=True, fingerprint=body.fingerprint)
    return d


@router.post("/forget")
def forget(request: Request, user: str = Depends(current_user)):
    d = helper("forget")
    audit(user, request.client.host, "offsite_forget", ok=True)
    return d


@router.post("/test")
def test(user: str = Depends(current_user)):
    return helper("test", timeout=150)


def _worker(j, by, ip, args=None):
    result, ok, err, last_line = None, False, "", ""
    args = args or ["run", by]
    try:
        p = subprocess.Popen([SUDO, "-n", HELPER, *args], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace",
                             env=ENV, stdin=subprocess.DEVNULL)
        for line in p.stdout:
            line = line.rstrip("\n")
            if line.startswith("RESULT "):
                try:
                    result = json.loads(line[7:])
                except ValueError:
                    pass
                continue
            if j is not None:
                containers._feed(j, line)
            last_line = line
        ok = p.wait(timeout=60) == 0
        if not ok:
            err = (result or {}).get("error") or last_line or "The copy failed"
    except Exception as e:
        err = str(e)[:300]
    finally:
        _run["on"] = False
    if j is not None:
        containers._finish(j, ok, err, result)
    r = result or {}
    if args[0] == "fetch":
        audit(by, ip, "offsite_fetch", target=args[1], ok=ok, size=r.get("size", 0), **({} if ok else {"error": err[:200]}))
        return
    audit(by, ip, "offsite_copy", ok=ok, sent_files=r.get("sent_files", 0), sent_bytes=r.get("sent_bytes", 0), deleted=r.get("deleted", 0),
          **({} if ok else {"error": err[:200]}))


def start(by, ip, job=True):
    with _lock:
        if _run["on"]:
            raise HTTPException(409, "A copy to the other server is running already.")
        _run["on"] = True
    j = containers._new_job("offsite", "Copy the backups to the other server", by) if job else None
    threading.Thread(target=_worker, args=(j, by, ip), daemon=True).start()
    return j


@router.post("/run")
def run(request: Request, user: str = Depends(current_user)):
    c = helper("status")
    if not c["config"]["host"] or not c["trusted"]:
        raise HTTPException(400, "Set the server and trust its key first.")
    return {"job": start(user, request.client.host)["id"]}


# ---- 7.1.0: getting a backup back
@router.post("/restore-key")
def restore_key(request: Request, user: str = Depends(current_user)):
    d = helper("rkey", "make")
    audit(user, request.client.host, "offsite_restore_key", ok=True)
    return d


@router.post("/restore-key/forget")
def restore_key_forget(request: Request, user: str = Depends(current_user)):
    d = helper("rkey", "forget")
    audit(user, request.client.host, "offsite_restore_key_forget", ok=True)
    return d


@router.get("/remote")
def remote(user: str = Depends(current_user)):
    return helper("list", timeout=200)


class Fetch(BaseModel):
    name: str = Field(pattern=NAME_RE, max_length=230)


@router.post("/fetch")
def fetch(body: Fetch, request: Request, user: str = Depends(current_user)):
    c = helper("status")
    if not c["config"]["host"] or not c["trusted"] or not c.get("restore_key"):
        raise HTTPException(400, "Set the server, trust its key and make the restore key first.")
    if ".." in body.name:
        raise HTTPException(400, "That is not a backup's name.")
    with _lock:
        if _run["on"]:
            raise HTTPException(409, "A copy to or from the other server is running already.")
        _run["on"] = True
    j = containers._new_job("offsite-fetch", "Bring back " + body.name, user)
    threading.Thread(target=_worker, args=(j, user, request.client.host, ["fetch", body.name, user]), daemon=True).start()
    return {"job": j["id"]}


# ---- once a day, and the alerts
def due(st, now=None):
    c = st.get("config") or {}
    if not c.get("enabled") or not st.get("trusted") or st.get("running"):
        return False
    lt = time.localtime(now or time.time())
    last = (st.get("last") or {}).get("t") or 0
    return lt.tm_hour >= c.get("hour", 4) and time.strftime("%Y-%m-%d", time.localtime(last)) != time.strftime("%Y-%m-%d", lt)


def alerts():
    """For alerts.py: the last copy failed, or no good copy for two days, while it is on; a restore key kept over a day (7.1.0)."""
    try:
        st = helper("status", timeout=30)
    except Exception:
        return []
    c = st.get("config") or {}
    rk = restore_key_alerts(st)
    if not c.get("enabled"):
        return rk
    out, last = rk, st.get("last") or {}
    where = f"{c.get('user')}@{c.get('host')}"
    if last and not last.get("ok"):
        out.append({"id": "offsite:failed", "severity": "warning", "kind": "offsite", "title": "Copying the backups to the other server failed",
                    "detail": f"{last.get('error') or 'rsync failed'} ({where}). It is tried again at the next copy; Copy now on the Backups page tries at once.",
                    "link": "/backups.html"})
    ok_t = st.get("last_ok") or 0
    if ok_t and time.time() - ok_t > STALE:
        out.append({"id": "offsite:stale", "severity": "warning", "kind": "offsite", "title": "No copy on the other server for 2 days",
                    "detail": f"The last good copy to {where} was {time.strftime('%Y-%m-%d %H:%M', time.localtime(ok_t))}.", "link": "/backups.html"})
    return out


def restore_key_alerts(st=None):
    """A restore key made over a day ago: its line on the other server lets anyone with this server's files read the backups."""
    try:
        st = st or helper("status", timeout=30)
    except Exception:
        return []
    t = st.get("restore_key_t") or 0
    if not st.get("restore_key") or not t or time.time() - t < RKEY_OLD:
        return []
    c = st.get("config") or {}
    return [{"id": "offsite:restore-key", "severity": "warning", "kind": "offsite", "title": "The restore key is still here",
             "detail": f"It can read the backups on {c.get('user')}@{c.get('host')}. When you have what you need, remove its line from "
                       "~/.ssh/authorized_keys there, then Forget the restore key on the Backups page.", "link": "/backups.html"}]


def watcher():
    time.sleep(240)
    while True:
        try:
            st = helper("status", timeout=60)
            if due(st):
                start("system", "-", job=False)
        except Exception as e:
            audit("system", "-", "offsite_schedule_failed", error=str(getattr(e, "detail", e))[:300])
        time.sleep(300)


def start_watcher():
    threading.Thread(target=watcher, name="offsite-copy", daemon=True).start()
