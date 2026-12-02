"""The LinuxServer.io catalog as app templates (6.85.0).

LinuxServer.io publishes every image it maintains, with the settings its own documentation gives (ports, folders,
variables, shared memory...), at https://api.linuxserver.io/api/v1/images?include_config=true. The package carries a
copy of that list (/usr/share/adminpanel/lsio-catalog.json, made from each image's readme-vars.yml the way their API
makes it), so the templates show without the panel downloading anything. Administrators can press "Update the list"
to download the newest one; it is kept in DATA/lsio-catalog.json and used instead of the built-in copy.

Each image becomes a template like the panel's own (apptemplates.py), with only what the New container form can do:
  * required ports, folders (under /srv/apps/NAME, named after the folder inside the container), variables
    (PUID, PGID and TZ from this server; a password-like variable gets a new random password in the browser) and
    shared memory (shm-size);
  * what is optional (more ports, folders, variables, a device for hardware video...) is listed in words, not filled in;
  * an image that cannot work without something the form deliberately does not offer (privileged mode, the host's
    network, extra capabilities, devices, a folder of the system itself, a range of ports) is listed with what it
    needs, and cannot be used from here: set it up with Compose (Stacks) after reading its instructions.
Deprecated images are left out. Nothing from the catalog is trusted as code: every value is checked again by the route
and by the Docker helper when the container is started."""
import json, os, re, ssl, time, urllib.request
from pathlib import Path
from paths import DATA

URL = "https://api.linuxserver.io/api/v1/images?include_config=true"
LOCAL = DATA / "lsio-catalog.json"
BUILT_IN = [Path("/usr/share/adminpanel/lsio-catalog.json"),
            Path(__file__).resolve().parent / "packaging/files/usr/share/adminpanel/lsio-catalog.json"]
MAX_BYTES = 8 * 1024 * 1024
TIMEOUT = 25
NAME = re.compile(r"^[a-z0-9][a-z0-9_.-]{0,62}$")
ENV_NAME = re.compile(r"^[A-Za-z_][A-Za-z0-9_.]{0,127}$")
SECRET = re.compile(r"PASS|PWD|SECRET|TOKEN|KEY", re.I)
PLACEHOLDER = re.compile(r"^$|password|passwd|changeme|change_me|secret|^<.*>$|^your", re.I)
WEB = re.compile(r"\b(web ?ui|webui|web interface|web gui|gui|http|https|web)\b", re.I)
# capabilities the stacks helper refuses (adminpanel-stacks BAD_CAPS): they give a container powers over this machine
BAD_CAPS = {"ALL", "SYS_ADMIN", "SYS_MODULE", "SYS_RAWIO", "SYS_PTRACE", "SYS_BOOT", "SYS_TIME", "DAC_READ_SEARCH", "BPF",
            "PERFMON", "MAC_ADMIN", "MAC_OVERRIDE", "SYSLOG"}
KEEP = ("name", "description", "category", "deprecated", "stable", "tags", "github_url", "project_url")
_cache = {"key": None, "data": None}


def trim(api):
    """The fields the templates use, from an answer of LinuxServer.io's API (or a copy of one), in the same shape."""
    items = (((api or {}).get("data") or {}).get("repositories") or {}).get("linuxserver")
    if not isinstance(items, list):
        raise ValueError("not a LinuxServer.io image list")
    out = []
    for i in items:
        if not isinstance(i, dict) or not isinstance(i.get("name"), str):
            continue
        x = {k: i[k] for k in KEEP if k in i}
        x["tags"] = (i.get("tags") or [])[:1]
        c = i.get("config") or {}
        x["config"] = {k: c[k] for k in ("privileged", "networking", "env_vars", "volumes", "ports", "custom", "security_opt", "devices", "caps")
                       if c.get(k) not in (None, [], "")}
        out.append(x)
    return {"status": "OK", "last_updated": str(api.get("last_updated", ""))[:40], "data": {"repositories": {"linuxserver": out}}}


def dumps(data):
    """The list as text, one image per line (so a new list shows as a readable change in git)."""
    items = data["data"]["repositories"]["linuxserver"]
    rows = ",\n".join(json.dumps(i, separators=(",", ":"), ensure_ascii=False) for i in items)
    return ('{"status":"OK","last_updated":' + json.dumps(data.get("last_updated", "")) + ',"data":{"repositories":{"linuxserver":[\n'
            + rows + '\n]}}}\n')


def _load():
    """(images, last_updated, source): the downloaded list when there is one, else the built-in copy."""
    for p, source in [(LOCAL, "downloaded")] + [(b, "built in") for b in BUILT_IN]:
        try:
            st = p.stat()
        except OSError:
            continue
        key = (str(p), st.st_mtime, st.st_size)
        if _cache["key"] != key:
            try:
                d = json.loads(p.read_text())
                _cache.update(key=key, data=(d["data"]["repositories"]["linuxserver"], str(d.get("last_updated", ""))[:40], source))
            except (OSError, ValueError, KeyError, TypeError):
                continue
        return _cache["data"]
    return [], "", "none"


def _txt(v, n=200):
    return re.sub(r"\s+", " ", str(v or "")).strip()[:n]


def _port(text):
    """'3000', '3000/udp', '127.0.0.1:3000' -> (ip, number, proto), or None for a range or anything odd."""
    t = str(text or "").strip()
    ip = ""
    if t.startswith("127.0.0.1:"):
        ip, t = "127.0.0.1", t[10:]
    proto = "tcp"
    if t.endswith(("/udp", "/tcp")):
        t, proto = t[:-4], t[-3:]
    if not t.isdigit() or not 1 <= int(t) <= 65535:
        return None
    return ip, int(t), proto


def _shm(v):
    m = re.fullmatch(r"(\d+(?:\.\d+)?)\s*([gm])b?", str(v or "").strip().lower())
    if not m:
        return None
    mb = float(m.group(1)) * (1024 if m.group(2) == "g" else 1)
    return int(mb) if 1 <= mb <= 65536 else None


def convert(i):
    """One LinuxServer.io image -> a template for apptemplates.resolve(), or None to leave it out."""
    name = str(i.get("name", ""))
    if i.get("deprecated") or not NAME.match(name):
        return None
    c = i.get("config") or {}
    tags = i.get("tags") or []
    tag = "latest" if i.get("stable", True) or not tags else str(tags[0].get("tag", "latest"))
    if not re.fullmatch(r"[A-Za-z0-9_.-]{1,128}", tag):
        tag = "latest"
    needs, extras, ports, vols, env = [], [], [], [], []
    caps, blockers = [], 0          # 6.86.0: a capability is the one need a stack can meet (the stacks helper refuses the rest)
    if c.get("privileged"):
        needs.append("privileged mode")
    if c.get("networking"):
        needs.append(f"the {_txt(c['networking'], 20)} network")
    for p in c.get("ports") or []:
        ext, inn, desc = _port(p.get("external")), _port(p.get("internal")), _txt(p.get("desc"), 120)
        if p.get("optional"):
            extras.append(f"Optional port {_txt(p.get('external'), 30)} → {_txt(p.get('internal'), 30)}: {desc}")
            continue
        if not ext or not inn:
            needs.append(f"the ports {_txt(p.get('external'), 30)}")
            continue
        web = "https" if "https" in desc.lower() or inn[1] == 443 else "http" if WEB.search(desc) and inn[2] == "tcp" else ""
        port = {"host": ext[1], "container": inn[1], "proto": inn[2], "about": desc}
        if web:
            port["web"] = web
        if ext[0]:
            port["local"] = True
        ports.append(port)
    used = set()
    for v in c.get("volumes") or []:
        target, host, desc = _txt(v.get("path"), 400), _txt(v.get("host_path"), 400), _txt(v.get("desc"), 120)
        ro = target.endswith((":ro", ":rw"))
        target, ro = (target[:-3], target.endswith(":ro")) if ro else (target, False)       # /audiobooks:ro is read only
        if not target.startswith("/") or target == "/":
            continue
        if not host.startswith("/path/to"):              # a folder or file of the system itself (/var/run/docker.sock, /dev/...)
            if v.get("optional"):
                extras.append(f"Optional: {host} → {target} ({desc}): a part of this machine itself, not offered here")
            else:
                needs.append(f"{host} of this machine")
            continue
        if v.get("optional"):
            extras.append(f"Optional folder → {target}: {desc}")
            continue
        # named after the folder in the container (/config -> /srv/apps/NAME/config, /data/movies -> .../movies)
        base = re.sub(r"[^a-z0-9_.-]+", "-", target.rstrip("/").rsplit("/", 1)[-1].lower()).strip("-.") or "data"
        b, n = base, 2
        while b in used:
            b, n = f"{base}-{n}", n + 1
        used.add(b)
        vols.append({"target": target, "source": b, "about": desc, **({"read_only": True} if ro else {})})
    for e in c.get("env_vars") or []:
        n, val, desc = str(e.get("name", "")), str(e.get("value", "")), _txt(e.get("desc"), 120)
        if not ENV_NAME.match(n):
            continue
        if e.get("optional"):
            extras.append(f"Optional variable {n}" + (f" (for example {_txt(val, 60)})" if val else "") + f": {desc}")
            continue
        mark = {"PUID": "@puid", "PGID": "@pgid", "TZ": "@tz"}.get(n)
        if not mark and SECRET.search(n) and PLACEHOLDER.search(val):
            mark = "@secret"
        env.append({"name": n, "value": mark or val[:500], "about": desc})
    shm = None
    for x in c.get("custom") or []:
        if x.get("name") == "shm-size" and not x.get("optional"):
            shm = _shm(x.get("value"))
        elif not x.get("optional"):
            extras.append(f"Its instructions also set --{_txt(x.get('name'), 40)} {_txt(x.get('value'), 60)}, which this form does not offer: {_txt(x.get('desc'), 120)}")
    for x in c.get("caps") or []:
        (extras.append(f"Optional capability {_txt(x.get('cap_add'), 30)} (not offered here): {_txt(x.get('desc'), 120)}") if x.get("optional")
         else (needs.append(f"the capability {_txt(x.get('cap_add'), 30)}"), caps.append(str(x.get("cap_add", "")).upper())))
    for x in c.get("devices") or []:
        (extras.append(f"Optional device {_txt(x.get('host_path'), 60)} (not offered here): {_txt(x.get('desc'), 120)}") if x.get("optional")
         else needs.append(f"the device {_txt(x.get('host_path'), 60)}"))
    for x in c.get("security_opt") or []:
        if not x.get("optional"):
            needs.append(f"the security option {_txt(x.get('run_var'), 60)}")
    blockers = len(set(needs)) - len(set(caps))
    if any(not re.fullmatch(r"[A-Z_]{2,30}", c) or c.removeprefix("CAP_") in BAD_CAPS for c in caps):
        blockers += 1
    cat = _txt(str(i.get("category") or "Other").split(",")[0], 40) or "Other"
    return {"id": "lsio-" + name, "title": name, "category": cat, "image": f"lscr.io/linuxserver/{name}:{tag}",
            "about": _txt(i.get("description"), 300), "docs": f"https://docs.linuxserver.io/images/docker-{name}/",
            "ports": ports, "volumes": vols, "env": env, "shm_mb": shm, "note": "", "source": "linuxserver.io",
            "needs": sorted(set(needs)), "extras": extras[:20], "icon_name": name,
            "cap_add": sorted(set(caps)), "stack_ok": blockers == 0}


def templates():
    """(templates, info) for apptemplates: every image that converts, and where the list came from."""
    items, updated, source = _load()
    out = [t for t in (convert(i) for i in items if isinstance(i, dict)) if t]
    return out, {"count": len(out), "updated": updated, "source": source}


def refresh():
    """Downloads the newest list from LinuxServer.io (administrators, 'Update the list'). Raises ValueError with words."""
    req = urllib.request.Request(URL, headers={"User-Agent": "AdminPanel", "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT, context=ssl.create_default_context()) as r:   # nosec B310: the fixed https address URL
            body = r.read(MAX_BYTES + 1)
    except Exception as e:
        raise ValueError(f"LinuxServer.io could not be reached: {str(e)[:150]}")
    if len(body) > MAX_BYTES:
        raise ValueError("The list from LinuxServer.io is larger than expected; the built-in one is kept.")
    try:
        data = trim(json.loads(body))
    except ValueError as e:
        raise ValueError(f"LinuxServer.io answered something unexpected: {str(e)[:150]}")
    n = sum(1 for i in data["data"]["repositories"]["linuxserver"] if convert(i))
    if n < 20:
        raise ValueError(f"The list from LinuxServer.io has only {n} usable images; the one in use is kept.")
    LOCAL.parent.mkdir(parents=True, exist_ok=True)
    tmp = LOCAL.with_suffix(".tmp")
    tmp.write_text(dumps(data))
    os.replace(tmp, LOCAL)
    return {"count": n, "updated": data["last_updated"] or time.strftime("%Y-%m-%d %H:%M:%S")}
