"""App templates (6.83.0): ready-made settings for well-known apps, to start one from the New container form.

The catalog is part of the panel (nothing is downloaded to show it). A template only fills in the New container form:
the image, a name, its ports, its folders under /srv/apps/NAME, its variables (PUID, PGID and TZ from this server,
a random password where the app wants one) and shared memory. The administrator reads it, changes what they like and
starts it with the same /api/containers/run as any other container, so the helper's checks (no privileged mode, no
system folders...) apply unchanged. Nothing in a template asks for more than that form can do.

Ports: each port in a template is suggested on its usual number, or the next free one when this machine or another
container uses it already. Who can reach it: a database is always "this machine only"; an app's web page is "VPN only"
when Quick VPN is set up (see vpnports.py), otherwise "all addresses", with the warning the form shows for those.

6.85.0: the whole LinuxServer.io catalog follows the panel's own templates (lsiocatalog.py): about 200 more apps, from a
copy in the package or the newest list an administrator downloaded with "Update the list". An image the panel's own
templates cover already is shown once, as the panel's own. An image that needs what the form does not offer (privileged
mode, the host's network, capabilities, devices...) comes with `needs` and cannot be used from here."""
import os, pwd, re
from fastapi import APIRouter, Depends, HTTPException, Request
from auth import current_user
from audit import audit

router = APIRouter(prefix="/api/containers/templates")
BASE = "/srv/apps"
NAME = re.compile(r"^[a-z0-9][a-z0-9_.-]{0,62}$")

# value markers: "@puid", "@pgid", "@tz" are this server's; "@secret" is a random password made in the browser
LSIO = [{"name": "PUID", "value": "@puid"}, {"name": "PGID", "value": "@pgid"}, {"name": "TZ", "value": "@tz"}]

# ports: web "http"/"https" marks the app's own page; local True keeps it on this machine only (databases)
# volumes: source "config" is the folder /srv/apps/NAME/config; "volume:x" is a Docker volume NAME_x
CATALOG = [
    {"id": "blender", "title": "Blender", "category": "Desktop apps", "image": "lscr.io/linuxserver/blender:latest",
     "about": "The 3D creation suite, in a desktop you open in the browser.",
     "docs": "https://docs.linuxserver.io/images/docker-blender/",
     "ports": [{"container": 3000, "web": "http"}, {"container": 3001, "web": "https"}],
     "volumes": [{"target": "/config", "source": "config"}], "env": LSIO, "shm_mb": 1024,
     "note": "It draws on the CPU only (no graphics card here), so a small server feels slow. Open the https port."},
    {"id": "firefox", "title": "Firefox", "category": "Desktop apps", "image": "lscr.io/linuxserver/firefox:latest",
     "about": "Firefox in a desktop you open in the browser: browse from this server's network.",
     "docs": "https://docs.linuxserver.io/images/docker-firefox/",
     "ports": [{"container": 3000, "web": "http"}, {"container": 3001, "web": "https"}],
     "volumes": [{"target": "/config", "source": "config"}], "env": LSIO, "shm_mb": 1024, "note": "Open the https port."},
    {"id": "libreoffice", "title": "LibreOffice", "category": "Desktop apps", "image": "lscr.io/linuxserver/libreoffice:latest",
     "about": "The office suite, in a desktop you open in the browser.",
     "docs": "https://docs.linuxserver.io/images/docker-libreoffice/",
     "ports": [{"container": 3000, "web": "http"}, {"container": 3001, "web": "https"}],
     "volumes": [{"target": "/config", "source": "config"}], "env": LSIO, "shm_mb": 1024, "note": "Open the https port."},
    {"id": "code-server", "title": "code-server", "category": "Development", "image": "lscr.io/linuxserver/code-server:latest",
     "about": "VS Code in the browser.", "docs": "https://docs.linuxserver.io/images/docker-code-server/",
     "ports": [{"container": 8443, "web": "http"}],
     "volumes": [{"target": "/config", "source": "config"}],
     "env": LSIO + [{"name": "PASSWORD", "value": "@secret"}],
     "note": "Sign in with the PASSWORD below (copy it before you start). Despite the port number, the page is plain http."},
    {"id": "jellyfin", "title": "Jellyfin", "category": "Media", "image": "lscr.io/linuxserver/jellyfin:latest",
     "about": "Your own films, series and music, streamed to any device.", "docs": "https://docs.linuxserver.io/images/docker-jellyfin/",
     "ports": [{"container": 8096, "web": "http"}],
     "volumes": [{"target": "/config", "source": "config"}, {"target": "/data/media", "source": "media"}], "env": LSIO,
     "note": "Put your media in /srv/apps/NAME/media (or change that folder to where it is already)."},
    {"id": "nextcloud", "title": "Nextcloud", "category": "Files", "image": "lscr.io/linuxserver/nextcloud:latest",
     "about": "Files, calendars and contacts in your own cloud.", "docs": "https://docs.linuxserver.io/images/docker-nextcloud/",
     "ports": [{"container": 443, "host": 8445, "web": "https"}],
     "volumes": [{"target": "/config", "source": "config"}, {"target": "/data", "source": "data"}], "env": LSIO,
     "note": "The first visit asks for an administrator account. SQLite is fine for a few people; pick MariaDB there for more."},
    {"id": "syncthing", "title": "Syncthing", "category": "Files", "image": "lscr.io/linuxserver/syncthing:latest",
     "about": "Keeps folders the same on your devices, without a cloud.", "docs": "https://docs.linuxserver.io/images/docker-syncthing/",
     "ports": [{"container": 8384, "web": "http"}, {"container": 22000}, {"container": 22000, "proto": "udp"}, {"container": 21027, "proto": "udp"}],
     "volumes": [{"target": "/config", "source": "config"}, {"target": "/data1", "source": "data"}], "env": LSIO,
     "note": "Set a password for its page in Settings → GUI first. Ports 22000 and 21027 are for your devices to sync."},
    {"id": "qbittorrent", "title": "qBittorrent", "category": "Media", "image": "lscr.io/linuxserver/qbittorrent:latest",
     "about": "A BitTorrent client with a web page.", "docs": "https://docs.linuxserver.io/images/docker-qbittorrent/",
     "ports": [{"container": 8080, "web": "http"}, {"container": 6881}, {"container": 6881, "proto": "udp"}],
     "volumes": [{"target": "/config", "source": "config"}, {"target": "/downloads", "source": "downloads"}],
     "env": LSIO + [{"name": "WEBUI_PORT", "value": "8080"}],
     "note": "The first password is in the container's log (Logs tab)."},
    {"id": "heimdall", "title": "Heimdall", "category": "Tools", "image": "lscr.io/linuxserver/heimdall:latest",
     "about": "A start page with links to all your apps.", "docs": "https://docs.linuxserver.io/images/docker-heimdall/",
     "ports": [{"container": 80, "host": 8081, "web": "http"}],
     "volumes": [{"target": "/config", "source": "config"}], "env": LSIO},
    {"id": "uptime-kuma", "title": "Uptime Kuma", "category": "Tools", "image": "louislam/uptime-kuma:1",
     "about": "Watches your websites and services, and tells you when one is down.", "docs": "https://github.com/louislam/uptime-kuma/wiki",
     "ports": [{"container": 3001, "web": "http"}],
     "volumes": [{"target": "/app/data", "source": "data"}], "env": [],
     "note": "The first visit asks for an administrator account."},
    {"id": "vaultwarden", "title": "Vaultwarden", "category": "Tools", "image": "vaultwarden/server:latest",
     "about": "A password manager server that the Bitwarden apps talk to.", "docs": "https://github.com/dani-garcia/vaultwarden/wiki",
     "ports": [{"container": 80, "host": 8082, "web": "http"}],
     "volumes": [{"target": "/data", "source": "data"}], "env": [],
     "note": "Its web vault works only over https: put it behind a website with a certificate (Websites page) before you use it."},
    {"id": "grafana", "title": "Grafana", "category": "Tools", "image": "grafana/grafana-oss:latest",
     "about": "Dashboards and graphs for your data.", "docs": "https://grafana.com/docs/grafana/latest/setup-grafana/installation/docker/",
     "ports": [{"container": 3000, "web": "http"}],
     "volumes": [{"target": "/var/lib/grafana", "source": "volume:data"}],
     "env": [{"name": "GF_SECURITY_ADMIN_PASSWORD", "value": "@secret"}],
     "note": "Sign in as admin with the GF_SECURITY_ADMIN_PASSWORD below (copy it before you start)."},
    {"id": "nginx", "title": "nginx (static site)", "category": "Web", "image": "nginx:stable",
     "about": "Serves the files in a folder as a website.", "docs": "https://hub.docker.com/_/nginx",
     "ports": [{"container": 80, "host": 8088, "web": "http"}],
     "volumes": [{"target": "/usr/share/nginx/html", "source": "html", "read_only": True}], "env": [],
     "note": "Put index.html in /srv/apps/NAME/html. For a website with a name and a certificate, the Websites page is easier."},
    {"id": "postgres", "title": "PostgreSQL", "category": "Databases", "image": "postgres:17",
     "about": "The PostgreSQL database, for apps on this machine.", "docs": "https://hub.docker.com/_/postgres",
     "ports": [{"container": 5432, "local": True}],
     "volumes": [{"target": "/var/lib/postgresql/data", "source": "volume:data"}],
     "env": [{"name": "POSTGRES_PASSWORD", "value": "@secret"}, {"name": "POSTGRES_USER", "value": "app"}, {"name": "POSTGRES_DB", "value": "app"}],
     "note": "Only this machine can reach it. Copy the password before you start; it is not shown again (only its name)."},
    {"id": "mariadb", "title": "MariaDB", "category": "Databases", "image": "lscr.io/linuxserver/mariadb:latest",
     "about": "The MariaDB (MySQL) database, for apps on this machine.", "docs": "https://docs.linuxserver.io/images/docker-mariadb/",
     "ports": [{"container": 3306, "local": True}],
     "volumes": [{"target": "/config", "source": "config"}],
     "env": LSIO + [{"name": "MYSQL_ROOT_PASSWORD", "value": "@secret"}, {"name": "MYSQL_USER", "value": "app"},
                    {"name": "MYSQL_PASSWORD", "value": "@secret"}, {"name": "MYSQL_DATABASE", "value": "app"}],
     "note": "Only this machine can reach it. Copy the passwords before you start; they are not shown again (only their names)."},
]


def _tz():
    """This server's time zone name, such as Africa/Accra, or Etc/UTC."""
    try:
        t = open("/etc/timezone").read().strip()
        if re.fullmatch(r"[A-Za-z0-9_+/-]{1,60}", t):
            return t
    except OSError:
        pass
    try:
        t = os.path.realpath("/etc/localtime").split("/zoneinfo/", 1)[1]
        if re.fullmatch(r"[A-Za-z0-9_+/-]{1,60}", t):
            return t
    except (OSError, IndexError):
        pass
    return "Etc/UTC"


def _ids(user):
    """PUID and PGID for linuxserver.io images: the signed-in person's own account when it is an ordinary one, else the
    first ordinary account on this machine, else 1000. The app's files in /srv/apps/NAME then belong to that person."""
    def ordinary(p):
        return 1000 <= p.pw_uid < 60000 and not p.pw_shell.endswith(("nologin", "false"))
    try:
        p = pwd.getpwnam(user)
        if ordinary(p):
            return p.pw_uid, p.pw_gid
    except (KeyError, TypeError):
        pass
    try:
        for p in sorted(pwd.getpwall(), key=lambda p: p.pw_uid):
            if ordinary(p):
                return p.pw_uid, p.pw_gid
    except OSError:
        pass
    return 1000, 1000


def _listening():
    """Ports something on this machine listens on (TCP) or has open (UDP), from /proc."""
    out = {"tcp": set(), "udp": set()}
    for proto in ("tcp", "udp"):
        for f in (f"/proc/net/{proto}", f"/proc/net/{proto}6"):
            try:
                lines = open(f).read().splitlines()[1:]
            except OSError:
                continue
            for line in lines:
                parts = line.split()
                if len(parts) < 4:
                    continue
                if proto == "tcp" and parts[3] != "0A":        # 0A is LISTEN
                    continue
                try:
                    out[proto].add(int(parts[1].rsplit(":", 1)[1], 16))
                except (ValueError, IndexError):
                    pass
    return out


def taken_ports(containers=()):
    """Ports in use: listening here, published by any container (running or not), or passed on from the VPN."""
    t = _listening()
    for c in containers:
        for m in re.finditer(r":(\d+)->\d+/(tcp|udp)", c.get("ports", "") or ""):
            t[m.group(2)].add(int(m.group(1)))
    try:
        import vpnports
        for p in vpnports.info().get("ports", []):
            t["tcp"].add(int(p["port"]))
    except Exception:
        pass
    return t


def free_port(want, proto, taken, also=()):
    """want, or the next number up that is free. 22, 80, 443 and 8443 are kept for SSH, websites and the panel even when
    nothing listens on them yet (so a template's port 80 or 443 is suggested on a higher number, as the catalog does)."""
    p = want
    while p <= 65535:
        if p not in taken[proto] and (p, proto) not in also and p not in (22, 80, 443, 8443):
            return p
        p += 1
    return want


def _image_repo(image):
    """The image without its tag or digest, and without the registry for the usual ones: lscr.io/linuxserver/x:1,
    ghcr.io/linuxserver/x and linuxserver/x are all linuxserver/x; nginx and docker.io/library/nginx are nginx."""
    r = (image or "").split("@", 1)[0]
    if ":" in r.rsplit("/", 1)[-1]:
        r = r.rsplit(":", 1)[0]
    for pre in ("lscr.io/", "ghcr.io/", "docker.io/", "registry-1.docker.io/", "index.docker.io/"):
        if r.startswith(pre):
            r = r[len(pre):]
            break
    return r[8:] if r.startswith("library/") else r


def resolve(t, taken, vpn, puid, pgid, tz, in_use=()):
    """One template as the form wants it. NAME in the folders is left as {name}: the page puts in the name chosen."""
    # ports keep their usual number when it is free; only those whose number is taken move (to numbers nothing else wants)
    want = [(p.get("host", p["container"]), p.get("proto", "tcp")) for p in t["ports"]]
    keep = [w[0] not in taken[w[1]] and w[0] not in (22, 80, 443, 8443) and want.index(w) == i for i, w in enumerate(want)]
    used = {w for w, k in zip(want, keep) if k}
    ports = []
    for p, w, k in zip(t["ports"], want, keep):
        proto = w[1]
        host = w[0] if k else free_port(w[0], proto, taken, used | set(want))
        used.add((host, proto))
        if p.get("local"):
            ip = "127.0.0.1"
        elif p.get("web") and vpn:
            ip = "vpn"
        else:
            ip = ""
        ports.append({"host": host, "container": p["container"], "proto": proto, "ip": ip, "web": p.get("web", ""),
                      "moved": host != p.get("host", p["container"]), "about": p.get("about", "")})
    vols = []
    for v in t["volumes"]:
        s = v["source"]
        src = "{name}_" + s[7:] if s.startswith("volume:") else f"{BASE}/{{name}}/{s}"
        vols.append({"source": src, "target": v["target"], "read_only": bool(v.get("read_only")), "about": v.get("about", "")})
    marks = {"@puid": str(puid), "@pgid": str(pgid), "@tz": tz}
    # a password is left empty here and made in the browser (secret: true), so no password is ever made or sent by the server
    env = [{"name": e["name"], "value": "" if e["value"] == "@secret" else marks.get(e["value"], e["value"]), "secret": e["value"] == "@secret"}
           for e in t["env"]]
    repo = _image_repo(t["image"])
    using = sorted(c["name"] for c in in_use if _image_repo(c.get("image", "")) == repo and c.get("name"))
    out = {k: t[k] for k in ("id", "title", "category", "image", "about", "docs")}
    out.update(note=t.get("note", ""), shm_mb=t.get("shm_mb"), ports=ports, volumes=vols, env=env, in_use=using[:5],
               source=t.get("source", "panel"), needs=list(t.get("needs", [])), extras=list(t.get("extras", [])))
    try:
        import containericons
        out["icon"] = containericons.pick(t["image"], t.get("icon_name", t["id"]))
    except Exception:
        out["icon"] = None
    return out


@router.get("")
def templates(user: str = Depends(current_user)):
    try:
        import containers
        cs = containers.listing(user).get("containers", [])
    except Exception:
        cs = []
    try:
        import vpnports
        v = vpnports.info()
    except Exception:
        v = {"vpn": False, "address": ""}
    taken = taken_ports(cs)
    puid, pgid = _ids(user)
    tz = _tz()
    try:
        import lsiocatalog
        more, info = lsiocatalog.templates()
    except Exception:
        more, info = [], {"count": 0, "updated": "", "source": "none"}
    ours = {_image_repo(t["image"]) for t in CATALOG}
    more = [t for t in more if _image_repo(t["image"]) not in ours]          # the panel's own template, with its notes, is shown once
    return {"base": BASE, "puid": puid, "pgid": pgid, "tz": tz, "vpn": bool(v.get("vpn")), "vpn_address": v.get("address", ""),
            "lsio": {**info, "count": len(more)},
            "templates": [resolve(t, taken, bool(v.get("vpn")), puid, pgid, tz, cs) for t in CATALOG + more]}


@router.post("/refresh")
def refresh(request: Request, user: str = Depends(current_user)):
    """6.85.0: download the newest LinuxServer.io list (administrators; roles.ADMIN_ONLY covers this route)."""
    import lsiocatalog
    try:
        out = lsiocatalog.refresh()
    except ValueError as e:
        audit(user, request.client.host, "lsio_catalog_refresh", ok=False, error=str(e)[:200])
        raise HTTPException(502, str(e))
    audit(user, request.client.host, "lsio_catalog_refresh", ok=True, count=out["count"])
    return out
