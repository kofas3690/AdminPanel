"""Logos for containers, images and stacks (6.76.0), as Portainer and homelab dashboards show them.

Like the distribution logo (distrologo.py), the panel ships no artwork of its own. The logos come from the open catalog
"dashboard-icons" (homarr-labs/dashboard-icons on GitHub, Apache License 2.0; each logo belongs to its project), fetched
when a page first needs one and then kept in DATA/icons, so each logo is downloaded once. The logo is picked from the
image's name: lscr.io/linuxserver/jellyfin:latest -> jellyfin. A container label adminpanel.icon=NAME picks another
logo from the catalog by hand.

Only PNG files are fetched and served (an SVG can carry scripts), each checked to be a real PNG of at most 512 KB,
only for names the catalog lists. The panel asks GitHub (raw.githubusercontent.com) for them, the same place it
already asks for its own updates; with no internet, or with logos turned off, the pages show the usual drawn icon.
An administrator can turn the logos off on the Containers page; nothing is fetched then. A PNG put in
/etc/adminpanel/container-logos/NAME.png is used before the catalog, also when logos from the internet are off.
"""
import json, os, re, ssl, threading, time, urllib.error, urllib.request
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import Response
from pydantic import BaseModel
from auth import current_user
from audit import audit
from paths import DATA

router = APIRouter(prefix="/api/containers")

BASE = "https://raw.githubusercontent.com/homarr-labs/dashboard-icons/main/"
LOCAL = "/etc/adminpanel/container-logos"
DIR = DATA / "icons"
NAME_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,79}$")
PNG = b"\x89PNG\r\n\x1a\n"
MAX_PNG = 512 * 1024
MAX_TREE = 4 * 1024 * 1024
CATALOG_AGE = 7 * 86400            # the list of logos is asked for again after a week
MISS_AGE = 3600                     # a failed download is tried again after an hour
TIMEOUT = 8
_lock = threading.Lock()
_state = {"names": None, "loaded": 0.0, "fetching": False, "misses": {}}

# image names whose logo has another name in the catalog
ALIASES = {"homeassistant": "home-assistant-alt", "home-assistant": "home-assistant-alt", "pihole": "pi-hole", "adguardhome": "adguard-home",
           "pms-docker": "plex-alt", "plex": "plex-alt", "plexinc": "plex-alt", "httpd": "apache", "node": "nodejs", "mongo": "mongodb",
           "eclipse-mosquitto": "mosquitto", "bitwarden_rs": "vaultwarden", "bitwardenrs": "vaultwarden", "ubuntu": "ubuntu-linux",
           "debian": "debian-linux", "alpine": "alpine-linux", "fedora": "fedora", "postgis": "postgresql", "timescaledb": "postgresql",
           "redis-stack": "redis", "valkey": "valkey", "docker-registry": "docker", "registry": "docker", "dind": "docker",
           "wg-easy": "wireguard", "wireguard": "wireguard", "transmission-openvpn": "transmission", "qbittorrent-nox": "qbittorrent",
           "nginx-unprivileged": "nginx", "openresty": "nginx", "code-server": "code-server", "pgadmin4": "pgadmin"}
GENERIC = {"server", "app", "web", "api", "backend", "frontend", "docker", "image", "main", "core", "service", "daemon", "worker"}
SUFFIXES = ("-server", "-ce", "-ee", "-oss", "-web", "-app", "-docker", "-official", "-community", "-alpine", "-slim", "-nightly",
            "-dev", "-beta", "server")


def _settings_file():
    return DIR / "settings.json"


def enabled():
    try:
        return bool(json.loads(_settings_file().read_text()).get("enabled", True))
    except (OSError, ValueError, AttributeError):
        return True


def _local(name):
    p = os.path.join(LOCAL, name + ".png")
    return p if NAME_RE.match(name) and os.path.isfile(p) else None


def _fetch(url, limit):
    req = urllib.request.Request(url, headers={"User-Agent": "AdminPanel"})
    with urllib.request.urlopen(req, timeout=TIMEOUT, context=ssl.create_default_context()) as r:   # nosec B310: a fixed https address
        data = r.read(limit + 1)
    if len(data) > limit:
        raise ValueError("too large")
    return data


def _load_catalog():
    """The logo names, from the copy in DATA/icons (fetched again when a week old, in the background)."""
    now = time.time()
    if _state["names"] is not None and now - _state["loaded"] < 600:
        return _state["names"]
    f = DIR / "tree.json"
    try:
        names = set(json.loads(f.read_text()))
        age = now - f.stat().st_mtime
    except (OSError, ValueError, TypeError):
        names, age = None, None
    if names is not None:
        _state.update(names=names, loaded=now)
    if (age is None or age > CATALOG_AGE) and enabled():
        _refresh_soon()
    return names


def _refresh_soon():
    with _lock:
        if _state["fetching"]:
            return
        _state["fetching"] = True
    threading.Thread(target=_refresh, daemon=True).start()


def _refresh():
    try:
        tree = json.loads(_fetch(BASE + "tree.json", MAX_TREE))
        names = sorted({x[:-4] for x in tree.get("png", []) if isinstance(x, str) and x.endswith(".png") and NAME_RE.match(x[:-4])})
        if len(names) > 50:
            DIR.mkdir(parents=True, exist_ok=True)
            tmp = DIR / "tree.json.new"
            tmp.write_text(json.dumps(names))
            os.replace(tmp, DIR / "tree.json")
            _state.update(names=set(names), loaded=time.time())
    except (OSError, ValueError, AttributeError, urllib.error.URLError):
        pass
    finally:
        _state["fetching"] = False


def candidates(image):
    """Logo names to try for an image reference, best first."""
    ref = str(image or "").lower().split("@", 1)[0]
    parts = ref.split("/")
    if len(parts) > 1 and ("." in parts[0] or ":" in parts[0] or parts[0] == "localhost"):
        parts = parts[1:]                                   # the registry: lscr.io, ghcr.io, localhost:5000
    last = parts[-1].split(":", 1)[0] if parts else ""
    out = []
    def add(n):
        n = n.replace("_", "-").strip("-")
        if n and n not in out:
            out.append(n)
    publisher = parts[-2] if len(parts) > 1 else ""
    if last in GENERIC and publisher:
        last = publisher                                    # vaultwarden/server -> vaultwarden
    for n in (last, last.replace("_", "-")):
        if n in ALIASES:
            add(ALIASES[n])
        add(n)
        for s in SUFFIXES:
            if n.endswith(s) and len(n) > len(s) + 1:
                add(n[: -len(s)])
                if n[: -len(s)] in ALIASES:
                    add(ALIASES[n[: -len(s)]])
    if len(parts) > 1 and parts[-2] not in ("library", "linuxserver", "bitnami", "hotio", "jc21", "lsiobase", "jlesage", "ghcr", "docker"):
        add(parts[-2])                                      # the publisher, e.g. jellyfin/jellyfin -> jellyfin
    return out[:12]


def pick(image, label=""):
    """The logo for an image (or the one a label names), or None."""
    names = _load_catalog() if enabled() else None
    want = [str(label).lower()] if label and NAME_RE.match(str(label).lower()) else []
    for n in want + candidates(image):
        if not NAME_RE.match(n):
            continue
        if _local(n) or (names is not None and n in names):
            return n
    return None


def pending():
    """True while the list of logos is still being fetched for the first time (the page asks again shortly)."""
    return enabled() and _state["names"] is None and _state["fetching"]


def add_icons(items, key="image", label_key="icon_label"):
    """Puts "icon" (a logo name or None) into each dict of items."""
    for it in items:
        if isinstance(it, dict):
            it["icon"] = pick(it.get(key, ""), it.get(label_key, ""))
    return items


def _get_png(name):
    p = _local(name)
    if p:
        with open(p, "rb") as fh:
            data = fh.read(MAX_PNG + 1)
        return data if data.startswith(PNG) and len(data) <= MAX_PNG else None
    if not enabled():
        return None
    f = DIR / "png" / (name + ".png")
    try:
        data = f.read_bytes()
        if data.startswith(PNG):
            return data
    except OSError:
        pass
    names = _load_catalog()
    if names is None or name not in names or time.time() - _state["misses"].get(name, 0) < MISS_AGE:
        return None
    try:
        data = _fetch(BASE + "png/" + name + ".png", MAX_PNG)
    except (OSError, ValueError, urllib.error.URLError):
        data = b""
    if not data.startswith(PNG):
        _state["misses"][name] = time.time()
        return None
    (DIR / "png").mkdir(parents=True, exist_ok=True)
    tmp = DIR / "png" / f"{name}.png.{os.getpid()}-{threading.get_ident()}.new"     # two pages asking at once each write their own
    tmp.write_bytes(data)
    os.replace(tmp, f)
    return data


@router.get("/logo/{name}.png")
def logo(name: str, user: str = Depends(current_user)):
    if not NAME_RE.match(name):
        raise HTTPException(404, "No such logo")
    data = _get_png(name)
    if data is None:
        raise HTTPException(404, "No such logo")
    return Response(data, media_type="image/png", headers={
        "Cache-Control": "private, max-age=86400", "X-Content-Type-Options": "nosniff",
        "Content-Security-Policy": "default-src 'none'; sandbox"})


class LogoSettings(BaseModel):
    enabled: bool


@router.get("/logos")
def logo_settings(user: str = Depends(current_user)):
    return {"enabled": enabled(), "catalog": _load_catalog() is not None, "source": BASE.rstrip("/"), "local": LOCAL}


@router.post("/logos")
def set_logo_settings(body: LogoSettings, request: Request, user: str = Depends(current_user)):
    """Administrators only (roles.ADMIN_WRITE)."""
    DIR.mkdir(parents=True, exist_ok=True)
    _settings_file().write_text(json.dumps({"enabled": body.enabled}))
    audit(user, request.client.host, "container_logos", enabled=body.enabled)
    if body.enabled:
        _load_catalog()
    return {"enabled": body.enabled}
