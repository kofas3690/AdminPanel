"""Which containers have a newer image (6.80.0), the way Portainer, Watchtower and Diun find out: without downloading.

Once a day (and when someone presses Check now), for each image name the containers run, such as jellyfin/jellyfin:latest,
the registry is asked which version that name points to now: a HEAD request for its manifest, which gives the digest
(sha256:...) and counts against no download limit. Docker kept the digest each image had when it was downloaded, so:
  current     the container runs the version the registry has now;
  downloaded  a newer version is already on this machine (Download, Update or Pull ran) but the container still runs
              the old one: Recreate it (or Apply its stack);
  update      the registry has a newer version;
  unknown     the registry could not be asked (no internet, a private registry that needs a password, ...): `error` says;
  pinned      the container was made from a fixed version (name@sha256:...), which never changes;
  local       the image was built here or has no registry digest, so there is nothing to compare.
A container with `update` or `downloaded` raises an alert (Alerts page, email, chat and the phone), each once.

Nothing is changed, downloaded or restarted here: updating is Recreate on the container's page, or Update for a stack.
The results are kept in DATA/image-updates.json. An administrator can switch the daily check off on the Containers page.
"""
import hashlib, json, os, re, ssl, threading, time, urllib.error, urllib.parse, urllib.request
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from auth import current_user
from audit import audit
from paths import DATA

router = APIRouter(prefix="/api/containers/updates")
FILE = DATA / "image-updates.json"
SETTINGS = DATA / "image-updates-settings.json"
EVERY = 24 * 3600                       # the daily check
STALE = 8 * 86400                       # older results are not shown
TIMEOUT = 10
MAX_REFS = 100
ACCEPT = ", ".join(["application/vnd.oci.image.index.v1+json", "application/vnd.docker.distribution.manifest.list.v2+json",
                    "application/vnd.docker.distribution.manifest.v2+json", "application/vnd.oci.image.manifest.v1+json"])
DIGEST = re.compile(r"^sha256:[0-9a-f]{64}$")
HOST = re.compile(r"^[a-z0-9]([a-z0-9.-]{0,250}[a-z0-9])?(:\d{1,5})?$")
REPO = re.compile(r"^[a-z0-9]+([._-]{1,2}[a-z0-9]+)*(/[a-z0-9]+([._-]{1,2}[a-z0-9]+)*){0,6}$")
TAG = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}$")
_lock = threading.Lock()
_running = {"on": False}


class NoRedirect(urllib.request.HTTPRedirectHandler):
    """Redirects are followed by hand (once, https only), so a password-free token is never sent to another host by accident."""
    def redirect_request(self, *a, **k):
        return None


_opener = urllib.request.build_opener(NoRedirect, urllib.request.HTTPSHandler(context=ssl.create_default_context()))


def enabled():
    try:
        return bool(json.loads(SETTINGS.read_text()).get("enabled", True))
    except (OSError, ValueError, AttributeError):
        return True


def parse_ref(ref):
    """'lscr.io/linuxserver/jellyfin:latest' -> ('lscr.io', 'linuxserver/jellyfin', 'latest', None); Docker Hub names get
    'registry-1.docker.io' and 'library/'. Returns None for something that is not an image name."""
    ref = str(ref or "").strip()
    if ref.startswith("sha256:") or re.fullmatch(r"[0-9a-f]{64}", ref):
        return None                                     # made from an image id: no name to ask a registry about
    digest = None
    if "@" in ref:
        ref, digest = ref.split("@", 1)
        if not DIGEST.match(digest):
            return None
    parts = ref.split("/")
    host = "registry-1.docker.io"
    if len(parts) > 1 and ("." in parts[0] or ":" in parts[0] or parts[0] == "localhost"):
        host = parts[0].lower()
        parts = parts[1:]
    if host in ("docker.io", "index.docker.io"):
        host = "registry-1.docker.io"
    last = parts[-1] if parts else ""
    name, _, tag = last.partition(":")
    parts[-1] = name
    repo = "/".join(parts)
    if host == "registry-1.docker.io" and "/" not in repo:
        repo = "library/" + repo
    tag = tag or "latest"
    if not HOST.match(host) or not REPO.match(repo) or not TAG.match(tag):
        return None
    return host, repo, tag, digest


def norm(ref):
    """The name a container was made from, with its tag: 'nginx' -> 'nginx:latest'."""
    p = parse_ref(ref)
    if not p:
        return str(ref)
    r = str(ref).split("@", 1)[0]
    last = r.rsplit("/", 1)[-1]
    return r if ":" in last else r + ":latest"


def _req(method, url, headers):
    req = urllib.request.Request(url, method=method, headers=dict(headers, **{"User-Agent": "AdminPanel"}))
    try:
        r = _opener.open(req, timeout=TIMEOUT)          # nosec B310: https only, built from a checked image name
        return r.status, dict(r.headers), (r.read(4 * 1024 * 1024) if method == "GET" else b"")
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers or {}), b""


def _token(challenge):
    """An anonymous token from the registry's sign-in service (WWW-Authenticate: Bearer realm=...,service=...,scope=...)."""
    if not challenge.lower().startswith("bearer "):
        return None
    f = dict(re.findall(r'(\w+)="([^"]*)"', challenge))
    realm = f.get("realm", "")
    if not realm.startswith("https://"):
        return None
    q = {k: f[k] for k in ("service", "scope") if f.get(k)}
    st, _, body = _req("GET", realm + ("&" if "?" in realm else "?") + urllib.parse.urlencode(q), {})
    if st != 200:
        return None
    try:
        j = json.loads(body)
    except ValueError:
        return None
    t = j.get("token") or j.get("access_token")
    return t if isinstance(t, str) and len(t) < 20000 else None


def remote_digest(ref):
    """(digest, '') or (None, why) for what the registry's name points to now."""
    p = parse_ref(ref)
    if not p:
        return None, "not an image name a registry knows"
    host, repo, tag, _ = p
    url = f"https://{host}/v2/{repo}/manifests/{tag}"
    h = {"Accept": ACCEPT}
    try:
        for _ in range(3):
            st, hd, _ = _req("HEAD", url, h)
            hd = {k.lower(): v for k, v in hd.items()}
            if st == 401 and "Authorization" not in h:
                tok = _token(hd.get("www-authenticate", ""))
                if not tok:
                    return None, "the registry wants a sign-in (a private image?)"
                h = dict(h, Authorization="Bearer " + tok)
                continue
            if st in (301, 302, 307, 308) and hd.get("location", "").startswith("https://"):
                url = hd["location"]                    # lscr.io -> ghcr.io; the token is for the first registry only
                h = {"Accept": ACCEPT}
                continue
            break
        if st == 404:
            return None, "the registry has no such name (renamed or removed?)"
        if st == 429:
            return None, "the registry asks to wait (too many requests)"
        if st != 200:
            return None, f"the registry answered {st}"
        dg = hd.get("docker-content-digest", "")
        if DIGEST.match(dg):
            return dg, ""
        st, _, body = _req("GET", url, h)               # a registry that gives no digest on HEAD: work it out
        if st == 200 and body:
            return "sha256:" + hashlib.sha256(body).hexdigest(), ""
        return None, "the registry gave no digest"
    except (OSError, ValueError, urllib.error.URLError) as e:
        return None, "could not reach the registry (" + str(getattr(e, "reason", e))[:120] + ")"


def check(containers, images, ask=None):
    """The results for the Containers page from the container list and the image list (adminpanel-docker / -images)."""
    by_id = {im["id"]: im for im in images if isinstance(im, dict) and im.get("id")}
    image_of = {}                                       # container name -> image id
    for im in by_id.values():
        for n in im.get("used_by") or []:
            image_of[n] = im["id"]
    tag_holder = {}                                     # "repo:tag" -> the image that has that name now
    for im in by_id.values():
        for t in im.get("tags") or []:
            tag_holder[norm(t)] = im
    refs, out, asked = {}, {}, {}
    for c in containers:
        name, ref = c.get("name", ""), str(c.get("image", ""))
        p = parse_ref(ref)
        row = {"id": c.get("id", ""), "image": ref, "ref": norm(ref), "status": "local", "error": "", "project": str(c.get("project", ""))[:100]}
        if not p:
            row["status"] = "local"
        elif p[3]:
            row["status"] = "pinned"
        else:
            mine = by_id.get(image_of.get(name, ""), {})
            if not mine.get("digests"):
                row["status"] = "local"                 # built here, or loaded from a file: nothing to compare
            else:
                refs.setdefault(row["ref"], None)
        out[name] = row
    ask = ask or remote_digest
    for ref in list(refs)[:MAX_REFS]:
        asked[ref] = ask(ref)
    for name, row in out.items():
        if row["ref"] not in asked:
            if row["status"] not in ("pinned", "local"):
                row.update(status="unknown", error="not checked (too many images)")
            continue
        dg, why = asked[row["ref"]]
        if not dg:
            row.update(status="unknown", error=why)
            continue
        mine = by_id.get(image_of.get(name, ""), {})
        holder = tag_holder.get(row["ref"], {})
        if dg in (mine.get("digests") or []):
            row["status"] = "current"
        elif dg in (holder.get("digests") or []):
            row["status"] = "downloaded"
        else:
            row["status"] = "update"
        row["remote"] = dg
    return out


def results():
    """The last check, or {} when there was none (or it is too old to trust)."""
    try:
        d = json.loads(FILE.read_text())
    except (OSError, ValueError):
        return {}
    if not isinstance(d, dict) or time.time() - (d.get("checked") or 0) > STALE:
        return {}
    return d


def status_of(name):
    return ((results().get("containers") or {}).get(name) or {}).get("status", "")


def forget(names=(), project=None):
    """After a Recreate or a stack Update the old answer is wrong: drop it until the next check."""
    with _lock:
        d = results()
        cs = d.get("containers") or {}
        gone = [n for n, r in cs.items() if n in names or (project and r.get("project") == project)]
        if not gone:
            return
        for n in gone:
            del cs[n]
        tmp = FILE.with_suffix(".json.new")
        tmp.write_text(json.dumps(d))
        os.replace(tmp, FILE)


def run_check(who="system"):
    """One check (in a thread). Returns False when one is already running."""
    with _lock:
        if _running["on"]:
            return False
        _running["on"] = True
    try:
        import containers, images
        cl = json.loads(containers.run("list", timeout=60).stdout)
        if not cl.get("running"):
            return True
        il = json.loads(images.run("list", timeout=90).stdout)
        res = check(cl.get("containers", []), il.get("images", []))
        DATA.mkdir(parents=True, exist_ok=True)
        tmp = FILE.with_suffix(".json.new")
        tmp.write_text(json.dumps({"checked": int(time.time()), "by": who, "containers": res}))
        os.replace(tmp, FILE)
        n = sum(1 for r in res.values() if r["status"] in ("update", "downloaded"))
        audit(who, "-", "image_updates_checked", found=n, unknown=sum(1 for r in res.values() if r["status"] == "unknown"))
    except Exception as e:                               # never let a check take the panel down
        audit(who, "-", "image_updates_failed", error=str(e)[:300])
    finally:
        _running["on"] = False
    return True


def alerts():
    """For alerts.py: one alert per container with a newer image (raised once each by the channels)."""
    if not enabled():
        return []
    out = []
    for name, r in sorted((results().get("containers") or {}).items()):
        if r.get("status") not in ("update", "downloaded"):
            continue
        how = ("It is downloaded already: recreate the container to use it." if r["status"] == "downloaded"
               else "Recreate the container on its page (or Update its stack) to get it.")
        out.append({"id": "image-update:" + name, "severity": "warning", "kind": "image-update", "container": name,
                    "title": f"A newer version of {r.get('ref', 'its image')} is available for {name}", "detail": how,
                    "link": "/container.html?id=" + r.get("id", "")})
    return out


def watcher():
    time.sleep(180)
    while True:
        try:
            if enabled() and time.time() - (results().get("checked") or 0) > EVERY:
                run_check()
        except Exception:                                # keep the loop alive whatever happens
            pass
        time.sleep(1800)


def start_watcher():
    threading.Thread(target=watcher, name="image-updates", daemon=True).start()


@router.get("")
def get(user: str = Depends(current_user)):
    r = results()
    return {"enabled": enabled(), "checking": _running["on"], "checked": r.get("checked"), "containers": r.get("containers") or {}}


@router.post("/check")
def check_now(request: Request, user: str = Depends(current_user)):
    """Check now (anyone who may act on containers): it only asks registries, it changes nothing."""
    r = results()
    if _running["on"]:
        return {"started": False, "checking": True}
    if r.get("checked") and time.time() - r["checked"] < 120:
        raise HTTPException(429, "Checked less than two minutes ago. Try again in a moment.")
    audit(user, request.client.host, "image_updates_check")
    threading.Thread(target=run_check, args=(user,), daemon=True).start()
    return {"started": True, "checking": True}


class Settings(BaseModel):
    enabled: bool


@router.post("/settings")
def settings(body: Settings, request: Request, user: str = Depends(current_user)):
    """Administrators only (roles.ADMIN_WRITE)."""
    DATA.mkdir(parents=True, exist_ok=True)
    SETTINGS.write_text(json.dumps({"enabled": body.enabled}))
    audit(user, request.client.host, "image_updates_settings", enabled=body.enabled)
    return {"enabled": body.enabled}
