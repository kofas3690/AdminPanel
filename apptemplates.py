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
mode, the host's network, capabilities, devices...) comes with `needs` and cannot be used from here.

6.86.0: any template can also become a stack (a Compose file for the Stacks editor, which checks it again before it is
saved and deployed): POST /api/containers/templates/stack. That is the way for a LinuxServer.io app whose only need is a
capability the stacks allow (NET_ADMIN for WireGuard or SWAG, IPC_LOCK for VS Code...), and for the ready pairs of an app
and its database below (STACKS). Passwords in a stack are made here, on the server, because the stack file keeps them
anyway (in /srv/adminpanel-stacks/NAME, readable by root only); they are shown once, in the editor."""
import os, pwd, re
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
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


# 6.86.0: an app with its database, as a stack. Folders "./x" are the stack's own (/srv/adminpanel-stacks/NAME/x);
# "volume:x" is a named volume; "@secret:x" is one random password, the same wherever x is used; "@puid" and the like
# as above. The database is never published: only the app reaches it, by its service name (db).
STACKS = [
    {"id": "stack-nextcloud", "title": "Nextcloud with MariaDB", "image": "lscr.io/linuxserver/nextcloud:latest",
     "about": "Nextcloud with its own MariaDB database, for more than a few people.", "docs": "https://docs.linuxserver.io/images/docker-nextcloud/",
     "services": {
         "app": {"image": "lscr.io/linuxserver/nextcloud:latest", "ports": [{"container": 443, "host": 8445, "web": "https"}],
                 "env": [("PUID", "@puid"), ("PGID", "@pgid"), ("TZ", "@tz")], "volumes": ["./config:/config", "./data:/data"], "depends_on": ["db"]},
         "db": {"image": "lscr.io/linuxserver/mariadb:latest",
                "env": [("PUID", "@puid"), ("PGID", "@pgid"), ("TZ", "@tz"), ("MYSQL_ROOT_PASSWORD", "@secret:root"),
                        ("MYSQL_DATABASE", "nextcloud"), ("MYSQL_USER", "nextcloud"), ("MYSQL_PASSWORD", "@secret:db")],
                "volumes": ["./db:/config"]}},
     "note": "On the first visit, choose MySQL/MariaDB as the database: user nextcloud, the MYSQL_PASSWORD below, database nextcloud, host db."},
    {"id": "stack-wordpress", "title": "WordPress with MariaDB", "image": "wordpress:latest",
     "about": "A WordPress website with its own MariaDB database, ready to install.", "docs": "https://hub.docker.com/_/wordpress",
     "services": {
         "app": {"image": "wordpress:latest", "ports": [{"container": 80, "host": 8086, "web": "http"}],
                 "env": [("WORDPRESS_DB_HOST", "db"), ("WORDPRESS_DB_USER", "wordpress"), ("WORDPRESS_DB_PASSWORD", "@secret:db"),
                         ("WORDPRESS_DB_NAME", "wordpress")], "volumes": ["./html:/var/www/html"], "depends_on": ["db"]},
         "db": {"image": "mariadb:11", "env": [("MARIADB_DATABASE", "wordpress"), ("MARIADB_USER", "wordpress"), ("MARIADB_PASSWORD", "@secret:db"),
                                              ("MARIADB_RANDOM_ROOT_PASSWORD", "1")], "volumes": ["volume:db:/var/lib/mysql"]}},
     "note": "The first visit asks for the site's name and its administrator. For a name and a certificate, put it behind a website (Websites page)."},
    {"id": "stack-gitea", "title": "Gitea with PostgreSQL", "image": "gitea/gitea:latest",
     "about": "Your own Git server (like a small GitHub), with its own PostgreSQL database.", "docs": "https://docs.gitea.com/installation/install-with-docker",
     "services": {
         "app": {"image": "gitea/gitea:latest", "ports": [{"container": 3000, "web": "http"}, {"container": 22, "host": 2222}],
                 "env": [("USER_UID", "@puid"), ("USER_GID", "@pgid"), ("GITEA__database__DB_TYPE", "postgres"), ("GITEA__database__HOST", "db:5432"),
                         ("GITEA__database__NAME", "gitea"), ("GITEA__database__USER", "gitea"), ("GITEA__database__PASSWD", "@secret:db")],
                 "volumes": ["./data:/data"], "depends_on": ["db"]},
         "db": {"image": "postgres:17", "env": [("POSTGRES_USER", "gitea"), ("POSTGRES_PASSWORD", "@secret:db"), ("POSTGRES_DB", "gitea")],
                "volumes": ["volume:db:/var/lib/postgresql/data"]}},
     "note": "The first visit shows Gitea's settings with the database filled in: press Install. Git over SSH uses the second port."},
]
for _s in STACKS:
    _s.update(category="App + database", kind="stack", source="panel", ports=[p for v in _s["services"].values() for p in v.get("ports", [])],
              volumes=[], env=[], needs=[], extras=[], stack_ok=True)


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


def pick_ports(specs, taken):
    """The host port for each spec ({container, host?, proto?}): its usual number when free, else the next free one;
    only the ports whose number is taken move, and never onto a number another one in the list wants."""
    want = [(p.get("host", p["container"]), p.get("proto", "tcp")) for p in specs]
    keep = [w[0] not in taken[w[1]] and w[0] not in (22, 80, 443, 8443) and want.index(w) == i for i, w in enumerate(want)]
    used, out = {w for w, k in zip(want, keep) if k}, []
    for w, k in zip(want, keep):
        host = w[0] if k else free_port(w[0], w[1], taken, used | set(want))
        used.add((host, w[1]))
        out.append(host)
    return out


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
    ports = []
    for p, host in zip(t["ports"], pick_ports(t["ports"], taken)):
        proto = p.get("proto", "tcp")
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
               source=t.get("source", "panel"), needs=list(t.get("needs", [])), extras=list(t.get("extras", [])),
               kind=t.get("kind", "container"), stack_ok=bool(t.get("stack_ok", not t.get("needs"))))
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
            "templates": [resolve(t, taken, bool(v.get("vpn")), puid, pgid, tz, cs) for t in CATALOG + STACKS + more]}


STACK_NAME = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")


def _secret():
    import secrets
    return secrets.token_urlsafe(18)


def build_stack(t, name, taken, vpn, vpn_address, puid, pgid, tz):
    """(compose text, VPN ports) for a template or a ready stack. Ports move off numbers in use as in resolve(); a web
    page is published on 127.0.0.1 when Quick VPN is set up, and listed in x-adminpanel: vpn, so it goes on the VPN
    when the stack is deployed (6.87.0); a database is never published."""
    import yaml
    marks, pw = {"@puid": str(puid), "@pgid": str(pgid), "@tz": tz}, {}
    def val(v):
        v = str(v)
        if v.startswith("@secret"):
            return pw.setdefault(v, _secret())
        return marks.get(v, v)
    if t.get("kind") == "stack":
        svcs = t["services"]
    else:                                   # one container: the template's own settings, folders inside the stack
        vols = []
        for v in t["volumes"]:
            src = v["source"]
            src = "volume:" + src[7:] if src.startswith("volume:") else "./" + src
            vols.append(f"{src}:{v['target']}" + (":ro" if v.get("read_only") else ""))
        svcs = {name: {"image": t["image"], "ports": t["ports"], "volumes": vols,
                       "env": [(e["name"], "@secret:" + e["name"] if e["value"] == "@secret" else e["value"]) for e in t["env"]],
                       "shm_mb": t.get("shm_mb"), "cap_add": t.get("cap_add") or []}}
    hosts = iter(pick_ports([p for sv in svcs.values() for p in sv.get("ports", [])], taken))
    vpn_ports, named, out, lines = [], {}, {}, []
    for sname, sv in svcs.items():
        d = {"image": sv["image"]}
        if t.get("kind") != "stack":
            d["container_name"] = name
        d["restart"] = "unless-stopped"
        ports = []
        for p in sv.get("ports", []):
            proto, host = p.get("proto", "tcp"), next(hosts)
            ip = "127.0.0.1:" if p.get("local") or (p.get("web") and vpn) else ""
            ports.append(f"{ip}{host}:{p['container']}" + ("/udp" if proto == "udp" else ""))
            if p.get("web") and vpn and not p.get("local") and proto == "tcp":
                vpn_ports.append(host)
                lines.append(f"# Port {host} ({p['web']}) is on this machine only, and goes on the Quick VPN when the stack is deployed "
                             f"(x-adminpanel: vpn): open it at {p['web']}://{vpn_address}:{host}")
            elif p.get("web") and not p.get("local"):
                lines.append(f"# Its page: {p['web']}://<this server>:{host} (on all addresses: anyone who can reach this server can open it)")
        if ports:
            d["ports"] = ports
        env = {k: val(v) for k, v in sv.get("env", [])}
        if env:
            d["environment"] = env
        vols = []
        for v in sv.get("volumes", []):
            if v.startswith("volume:"):
                vname, rest = v[7:].split(":", 1)
                named[vname] = {}
                vols.append(f"{vname}:{rest}")
            else:
                vols.append(v)
        if vols:
            d["volumes"] = vols
        if sv.get("shm_mb"):
            d["shm_size"] = f"{int(sv['shm_mb'])}m"
        if sv.get("cap_add"):
            d["cap_add"] = list(sv["cap_add"])
        if sv.get("depends_on"):
            d["depends_on"] = list(sv["depends_on"])
        out[sname] = d
    doc = {"x-adminpanel": {"vpn": sorted(set(vpn_ports))}, "services": out} if vpn_ports else {"services": out}   # 6.87.0
    if named:
        doc["volumes"] = named
    head = [f"# {t['title']}, made from the template (AdminPanel 6.86.0). Read it, change what you like, then Save and deploy.",
            f"# Instructions: {t['docs']}"]
    if t.get("note"):
        head.append("# " + t["note"].replace("NAME", name))
    if pw:
        head.append("# The passwords below were made at random for this stack. They are kept in its file (readable by root only).")
    if t.get("cap_add"):
        head.append(f"# cap_add: {', '.join(t['cap_add'])} is what its instructions ask for.")
    if t.get("extras"):
        head.append("# Also in its instructions, not filled in (add what you need, if the stack checks allow it):")
        head += ["#   " + x for x in t["extras"]]
    text = "\n".join(head + lines) + "\n" + yaml.safe_dump(doc, sort_keys=False, default_flow_style=False, allow_unicode=True)
    return text, sorted(set(vpn_ports))


class StackAsk(BaseModel):
    id: str = Field(min_length=1, max_length=80)
    name: str = Field(min_length=1, max_length=64)


@router.post("/stack")
def as_stack(body: StackAsk, user: str = Depends(current_user)):
    """6.86.0: a template as a Compose file for the Stacks editor. Nothing is saved or started here."""
    if not STACK_NAME.match(body.name):
        raise HTTPException(400, "A stack name is small letters, digits, _ and - (up to 64), starting with a letter or digit.")
    try:
        import lsiocatalog
        more = lsiocatalog.templates()[0]
    except Exception:
        more = []
    t = next((x for x in CATALOG + STACKS + more if x["id"] == body.id), None)
    if not t:
        raise HTTPException(404, "There is no such template.")
    if not t.get("stack_ok", not t.get("needs")):
        raise HTTPException(400, f"{t['title']} needs {', '.join(t['needs'])}, which stacks do not offer either.")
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
    puid, pgid = _ids(user)
    text, vpn_ports = build_stack(t, body.name, taken_ports(cs), bool(v.get("vpn")), v.get("address", ""), puid, pgid, _tz())
    return {"name": body.name, "yaml": text, "vpn_ports": vpn_ports}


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
