"""Docker Hub as a source for new containers (7.9.102).

The New container picker had two sources already: the panel's own templates and the LinuxServer.io catalog (apptemplates.py,
lsiocatalog.py). This adds Docker Hub: search its public images, see each one's tags (with the processors each tag is built
for, and whether this server's is one of them), then fill the New container form with the image, or only download it.

Docker Hub's public API is read without an account, at fixed https addresses on hub.docker.com:
  /v2/search/repositories/?query=Q&page=N&page_size=25     the search
  /v2/repositories/NAMESPACE/NAME/tags?page=N&page_size=25&ordering=last_updated     its tags, newest first
Only administrators may search (as for every other part of starting a container): each search is a request from this
server to Docker Hub. Answers are kept 10 minutes, so typing and paging back costs nothing. Nothing from Docker Hub is
trusted as code: every name and tag is checked here, and again by the route and the Docker helper when the container is
started. An image from Docker Hub brings no ports or folders of its own: the page reads them from the image itself once
it has been downloaded (the image's EXPOSE and VOLUME lines, through /api/containers/images/inspect)."""
import json, platform, re, ssl, threading, time, urllib.error, urllib.parse, urllib.request
from fastapi import APIRouter, Depends, HTTPException
from auth import current_user

router = APIRouter(prefix="/api/containers/hub")
BASE = "https://hub.docker.com"
TIMEOUT = 15
MAX_BYTES = 2 * 1024 * 1024
KEEP_FOR = 600
PAGE = 25
QUERY = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 ._/:-]{0,79}$")
PART = r"[a-z0-9]+(?:(?:[._]|__|-+)[a-z0-9]+)*"
REPO = re.compile(rf"^(?:{PART}/)?{PART}$")
TAG = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}$")
ARCH = {"x86_64": "amd64", "amd64": "amd64", "aarch64": "arm64", "arm64": "arm64", "armv7l": "arm", "armv6l": "arm",
        "ppc64le": "ppc64le", "s390x": "s390x", "riscv64": "riscv64", "i686": "386", "i386": "386"}
_cache = {}
_lock = threading.Lock()


def here_arch():
    return ARCH.get(platform.machine().lower(), platform.machine().lower())


def _admin(user):
    import security
    if not security.is_admin(user):
        raise HTTPException(403, "Only administrators can search Docker Hub")


def fetch(path):
    """GET a fixed Docker Hub address (path is built here from checked parts), as JSON; kept 10 minutes."""
    url = BASE + path
    now = time.time()
    with _lock:
        hit = _cache.get(url)
        if hit and now - hit[0] < KEEP_FOR:
            return hit[1]
    req = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "AdminPanel (Docker Hub search)"})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT, context=ssl.create_default_context()) as r:   # nosec B310: https://hub.docker.com only
            body = r.read(MAX_BYTES + 1)
    except urllib.error.HTTPError as e:
        if e.code == 404:
            raise HTTPException(404, "Docker Hub has no such image")
        if e.code == 429:
            raise HTTPException(503, "Docker Hub asks to wait a little (too many requests). Try again in a minute.")
        raise HTTPException(502, f"Docker Hub answered {e.code}")
    except Exception as e:
        raise HTTPException(502, "Docker Hub could not be reached from this server: " + str(getattr(e, "reason", e))[:150])
    if len(body) > MAX_BYTES:
        raise HTTPException(502, "Docker Hub's answer was too large")
    try:
        data = json.loads(body)
    except ValueError:
        raise HTTPException(502, "Docker Hub answered something unexpected")
    with _lock:
        if len(_cache) > 300:
            _cache.clear()
        _cache[url] = (now, data)
    return data


def _txt(v, n=300):
    return re.sub(r"[\x00-\x1f\x7f]+", " ", v).strip()[:n] if isinstance(v, str) else ""


def _int(v):
    return v if isinstance(v, int) and v >= 0 else 0


def full_repo(name):
    """'nginx' -> 'library/nginx' (an official image); 'owner/app' stays."""
    return name if "/" in name else "library/" + name


def image_ref(name, tag="latest"):
    """The name to download, the same for Docker and Podman: docker.io/library/nginx:1.27."""
    return f"docker.io/{full_repo(name)}:{tag}"


def item(r):
    if not isinstance(r, dict):
        return None
    name = _txt(r.get("repo_name") or r.get("name"), 200)
    ns = _txt(r.get("namespace") or r.get("repo_owner"), 100)
    if name and "/" not in name and ns and ns != "library":
        name = f"{ns}/{name}"
    if name.startswith("library/"):
        name = name[8:]
    if not REPO.fullmatch(name):
        return None
    official = bool(r.get("is_official")) or "/" not in name
    cats = [_txt(c.get("name"), 40) for c in (r.get("categories") or []) if isinstance(c, dict) and _txt(c.get("name"), 40)][:6]
    return {"name": name, "image": image_ref(name).rsplit(":", 1)[0], "official": official, "categories": cats,
            "publisher": "Docker" if official else name.split("/")[0],
            "updated": _txt(r.get("last_updated"), 40),
            "description": _txt(r.get("short_description") or r.get("description")), "stars": _int(r.get("star_count")),
            "pulls": _int(r.get("pull_count")), "page": f"{BASE}/{'_/' + name if '/' not in name else 'r/' + name}"}


@router.get("/search")
def search(q: str, page: int = 1, user: str = Depends(current_user)):
    _admin(user)
    q = q.strip()
    if not QUERY.fullmatch(q):
        raise HTTPException(400, "Search with letters, digits and . _ / - (up to 80)")
    page = max(1, min(page, 40))
    d = fetch(f"/v2/search/repositories/?{urllib.parse.urlencode({'query': q, 'page': page, 'page_size': PAGE})}")
    res = d.get("results") if isinstance(d, dict) else None
    out = [x for x in (item(r) for r in (res if isinstance(res, list) else [])) if x]
    # an exact name first (searching "nginx" should show nginx before nginx-proxy-manager), then official images
    out.sort(key=lambda x: (x["name"] != q.lower() and x["name"].split("/")[-1] != q.lower(), not x["official"]))
    try:
        import containericons                       # the logo of a known app, as on the other pages (when logos are on)
        containericons.add_icons(out, key="image")
    except Exception:
        for x in out:
            x.setdefault("icon", None)
    return {"results": out, "count": _int(d.get("count")) if isinstance(d, dict) else 0, "page": page,
            "more": bool(isinstance(d, dict) and d.get("next"))}


# 7.9.103: the front page shows images from every publisher, not only Docker's own. Docker Hub has no public list of its
# most pulled images across publishers, so the panel asks each of these well-known publishers for its most pulled
# images (the same documented address as for Docker's own), all at once, and puts them together, most pulled first.
PUBLISHERS = ["library", "bitnami", "linuxserver", "grafana", "prom", "portainer", "jc21", "hashicorp", "n8nio", "ollama",
              "nextcloud", "gitea", "jellyfin", "homeassistant", "minio", "louislam", "vaultwarden", "nginxinc", "rancher",
              "gitlab", "jenkins", "nodered", "containrrr", "pihole", "adguard", "filebrowser", "sonatype", "amazon",
              "apache", "influxdb", "redis", "mongodb", "kong", "traefik", "eclipse", "localstack", "langchain"]
NS = re.compile(rf"^{PART}$")


_down = {}                                        # publisher -> when Docker Hub last failed to answer for it


def _namespace(ns, n):
    """One publisher's most pulled public images; None when Docker Hub does not answer for it (then it is not asked
    again for two minutes, so a slow Docker Hub does not make every visit wait)."""
    if time.time() - _down.get(ns, 0) < 120:
        return None
    try:
        d = fetch(f"/v2/namespaces/{ns}/repositories?page_size={n}&ordering=-pull_count")
    except HTTPException:
        _down[ns] = time.time()
        return None
    res = d.get("results") if isinstance(d, dict) else None
    out = []
    for r in res if isinstance(res, list) else []:
        if not isinstance(r, dict) or r.get("is_private") or str(r.get("status_description", "active")) not in ("active", ""):
            continue
        x = item(dict(r, namespace=ns, is_official=(ns == "library")))
        if x and x["pulls"] > 0:
            out.append(x)
    return out


@router.get("/browse")
def browse(user: str = Depends(current_user)):
    """Before any search, as on Docker Hub's front page: the most pulled images of Docker's own (100) and of the
    publishers above (25 each), together, most pulled first, with their categories and publishers. Kept 10 minutes."""
    _admin(user)
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=6) as ex:
        parts = list(ex.map(lambda ns: _namespace(ns, 100 if ns == "library" else 25), [p for p in PUBLISHERS if NS.fullmatch(p)]))
    if all(p is None for p in parts):
        raise HTTPException(502, "Docker Hub could not be reached from this server")
    seen, out = set(), []
    for x in (x for p in parts if p for x in p):
        if x["name"] not in seen:
            seen.add(x["name"]); out.append(x)
    out.sort(key=lambda x: -x["pulls"])
    try:
        import containericons
        containericons.add_icons(out, key="image")
    except Exception:
        for x in out:
            x.setdefault("icon", None)
    cats, pubs = {}, {}
    for x in out:
        for c in x["categories"]:
            cats[c] = cats.get(c, 0) + 1
        pubs[x["publisher"]] = pubs.get(x["publisher"], 0) + 1
    return {"results": out, "categories": sorted(cats.items(), key=lambda kv: kv[0].lower()),
            "publishers": sorted(pubs.items(), key=lambda kv: (kv[0] != "Docker", kv[0].lower())),
            "missing": sum(1 for p in parts if p is None)}


@router.get("/tags")
def tags(repo: str, page: int = 1, user: str = Depends(current_user)):
    _admin(user)
    repo = repo.strip().lower()
    if repo.startswith("docker.io/"):
        repo = repo[10:]
    if repo.startswith("library/"):
        repo = repo[8:]
    if not REPO.fullmatch(repo):
        raise HTTPException(400, "Invalid image name")
    page = max(1, min(page, 40))
    d = fetch(f"/v2/repositories/{full_repo(repo)}/tags?page={page}&page_size={PAGE}&ordering=last_updated")
    me = here_arch()
    out = []
    for t in (d.get("results") or []) if isinstance(d, dict) else []:
        if not isinstance(t, dict) or not TAG.fullmatch(str(t.get("name", ""))):
            continue
        archs = []
        for im in t.get("images") or []:
            if isinstance(im, dict) and im.get("os", "linux") == "linux" and isinstance(im.get("architecture"), str):
                a = _txt(im["architecture"], 20) + ("/" + _txt(im["variant"], 10) if isinstance(im.get("variant"), str) and im["variant"] else "")
                if a and a not in archs and a != "unknown":
                    archs.append(a)
        out.append({"name": t["name"], "image": image_ref(repo, t["name"]), "updated": _txt(t.get("last_updated") or t.get("tag_last_pushed"), 40),
                    "size": _int(t.get("full_size")), "archs": archs[:20],
                    "here": not archs or any(a.split("/")[0] == me for a in archs)})
    return {"repo": repo, "image": image_ref(repo).rsplit(":", 1)[0], "arch": me, "tags": out, "page": page,
            "more": bool(isinstance(d, dict) and d.get("next"))}
