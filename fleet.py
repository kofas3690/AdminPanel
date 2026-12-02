"""Servers page: a list of other AdminPanel servers with their status and a link to each.

Nothing is shared with the other servers and nothing is proxied: every server keeps its own
administrators, 2FA and audit log. This page only asks each one "are you there, and which version
are you?" (GET /api/health, which needs no login and tells nothing else), and pins the other
server's TLS certificate so a changed or swapped certificate is noticed.
"""
import email.utils, hashlib, ipaddress, json, socket, ssl, threading, time, uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from audit import audit
from auth import current_user
from store import PersistentDict

router = APIRouter(prefix="/api/fleet")
health_router = APIRouter()

hosts = PersistentDict("fleet_hosts")        # id -> {name, url, fp, by, added}
MAX_HOSTS = 50
TIMEOUT = 4                                  # seconds to connect, and to read the answer
MAX_ANSWER = 4096                            # bytes read from another server
CACHE_FOR = 15                               # seconds a status stays fresh
_cache = {}                                  # id -> (time, result)
_cache_lock = threading.Lock()
_pool = ThreadPoolExecutor(max_workers=8)


def own_version():
    try:
        return (Path(__file__).parent / "VERSION").read_text().strip()[:40] or "unknown"
    except OSError:
        return "unknown"


@health_router.get("/api/health")
def health():
    """Used by other AdminPanel servers. Answers with the version only, and needs no login."""
    return {"app": "adminpanel", "version": own_version()}


# ------------------------------------------------------------------ talking to another server
class BadUrl(ValueError):
    pass


def parse_url(text):
    """Returns (host, port, origin). Only https, no user name, no path, no link-local addresses."""
    try:
        u = urlsplit(text.strip())
        port = u.port or 443
    except ValueError:
        raise BadUrl("That is not a valid address")
    if u.scheme != "https":
        raise BadUrl("The address must start with https://")
    if not u.hostname or u.username or u.password or u.query or u.fragment or u.path not in ("", "/"):
        raise BadUrl("Use only the address, for example https://192.168.1.20:8443/")
    host = u.hostname.lower()
    if len(host) > 253 or any(c in host for c in " \t\r\n\\'\""):
        raise BadUrl("That is not a valid address")
    shown = f"[{host}]" if ":" in host else host
    origin = f"https://{shown}" + (f":{port}" if port != 443 else "") + "/"
    return host, port, origin


def pick_address(host, port):
    """Resolves the name once, and refuses addresses that can never be an AdminPanel server."""
    try:
        infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except OSError:
        raise OSError("the name could not be resolved")
    for fam, _t, _p, _c, sa in infos:
        ip = ipaddress.ip_address(sa[0].split("%")[0])
        if ip.is_link_local or ip.is_unspecified or ip.is_multicast:
            raise OSError("that address is not allowed")
        return fam, sa
    raise OSError("the name could not be resolved")


def ask(url, pin=None):
    """Connects to another server and returns {status, fp, version, ms, error}.

    status: up | down | cert_changed | not_adminpanel. The connection is made to the address chosen
    above, the certificate is read (not trusted blindly: it is compared with the pin), and one plain
    GET /api/health is sent. Redirects are never followed and the answer is capped.
    """
    t0 = time.time()
    host, port, _ = parse_url(url)
    sock = tls = None
    try:
        fam, sa = pick_address(host, port)
        sock = socket.socket(fam, socket.SOCK_STREAM)
        sock.settimeout(TIMEOUT)
        sock.connect(sa)
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE          # identity comes from the pinned fingerprint instead
        ctx.minimum_version = ssl.TLSVersion.TLSv1_2
        tls = ctx.wrap_socket(sock, server_hostname=None if ":" in host or host.replace(".", "").isdigit() else host)
        fp = hashlib.sha256(tls.getpeercert(binary_form=True)).hexdigest()
        if pin and fp != pin:
            return {"status": "cert_changed", "fp": fp, "ms": int((time.time() - t0) * 1000)}
        shown = f"[{host}]" if ":" in host else host
        t_send = time.time()
        tls.sendall((f"GET /api/health HTTP/1.1\r\nHost: {shown}:{port}\r\nUser-Agent: adminpanel-fleet\r\n"
                     "Accept: application/json\r\nConnection: close\r\n\r\n").encode())
        data = b""
        while len(data) < MAX_ANSWER:
            chunk = tls.recv(MAX_ANSWER - len(data))
            if not chunk:
                break
            data += chunk
        t_recv = time.time()
        head, _, body = data.partition(b"\r\n\r\n")
        if not head.startswith(b"HTTP/1.1 200") and not head.startswith(b"HTTP/1.0 200"):
            return {"status": "not_adminpanel", "fp": fp, "ms": int((time.time() - t0) * 1000)}
        try:
            j = json.loads(body.decode("utf-8", "replace"))
        except ValueError:
            j = None
        if not isinstance(j, dict) or j.get("app") != "adminpanel" or not isinstance(j.get("version"), str):
            return {"status": "not_adminpanel", "fp": fp, "ms": int((time.time() - t0) * 1000)}
        out = {"status": "up", "fp": fp, "version": j["version"][:40], "ms": int((time.time() - t0) * 1000)}
        skew = clock_skew(head, t_send, t_recv)
        if skew is not None:
            out["skew"] = skew
        return out
    except (OSError, ssl.SSLError) as e:
        return {"status": "down", "error": short_error(e), "ms": int((time.time() - t0) * 1000)}
    finally:
        for s in (tls, sock):
            try:
                if s:
                    s.close()
            except OSError:
                pass


# ------------------------------------------------------------------ 6.67.0: whose clock is off
CLOCK_FAR = 120                              # seconds: as clockhealth.FAR; sign-in codes fail long before this
CLOCK_EVERY = 600                            # seconds between the alerts' own look at every server


def clock_skew(head, t_send, t_recv):
    """How many seconds the other server's clock is ahead of this one's (negative: behind), from the Date header every
    web server sends (so this asks nothing new), or None. The Date header has whole seconds, so it is right to a second
    or so; the time on the way is taken off by comparing with the middle of the request."""
    for line in head.split(b"\r\n")[1:]:
        k, _, v = line.partition(b":")
        if k.strip().lower() == b"date":
            try:
                d = email.utils.parsedate_to_datetime(v.decode("ascii", "replace").strip())
            except (TypeError, ValueError, IndexError):
                return None
            if d is None or d.tzinfo is None:
                return None
            s = d.timestamp() - (t_send + t_recv) / 2
            return int(round(s)) if abs(s) < 10 * 365 * 86400 else None
    return None


def skew_words(s):
    """"5 h 5 min behind", "3 min ahead of" (this server's clock)."""
    a = abs(s)
    amount = f"{a} s" if a < 120 else f"{a // 60} min" if a < 7200 else f"{a // 3600} h {a % 3600 // 60} min"
    return amount + (" behind" if s < 0 else " ahead of")


_clock_look = [0.0]


def _look_all():
    for hid, rec in list(hosts.items()):
        try:
            status_of(hid, rec, fresh=True)
        except Exception:
            pass


def clock_alerts(cfg=None):
    """6.67.0: one alert per listed server whose clock is more than 2 minutes from this server's, while this server's own
    clock is synchronized (otherwise this server's own clock alert says what is wrong, and no comparison is trusted).
    It reads only what the last look found, so the Alerts page never waits for the network; every 10 minutes it starts a
    fresh look at every listed server in the background."""
    now = time.time()
    if hosts.items() and now - _clock_look[0] >= CLOCK_EVERY:
        _clock_look[0] = now
        _pool.submit(_look_all)
    try:
        import clockhealth
        if not clockhealth.info().get("synced"):
            return []
    except Exception:
        return []
    out = []
    for hid, rec in hosts.items():
        with _cache_lock:
            hit = _cache.get(hid)
        st = hit[1] if hit and hit[2] == rec.get("fp") and now - hit[0] < 2 * CLOCK_EVERY else None
        if not st or st.get("status") != "up" or not isinstance(st.get("skew"), int) or abs(st["skew"]) <= CLOCK_FAR:
            continue
        out.append({"id": "fleet-clock:" + hid, "severity": "warning", "kind": "fleet-clock", "host": rec["name"],
                    "title": f"{rec['name']}: its clock is {skew_words(st['skew'])} this server's",
                    "detail": "Sign-in codes (two-step verification) fail there while its clock is wrong. Open its Date & time page: "
                              "it says what is wrong and can fix it.", "link": "/fleet.html"})
    return out


def short_error(e):
    if isinstance(e, socket.timeout) or "timed out" in str(e):
        return "no answer (timed out)"
    if isinstance(e, ConnectionRefusedError):
        return "connection refused"
    if isinstance(e, ssl.SSLError):
        return "not a TLS server"
    msg = str(e)
    return (msg.split("] ")[-1] if msg else type(e).__name__)[:80]


def status_of(hid, rec, fresh=False):
    now = time.time()
    with _cache_lock:
        hit = _cache.get(hid)
        if hit and not fresh and now - hit[0] < CACHE_FOR and hit[2] == rec["fp"]:
            return hit[1]
    result = ask(rec["url"], rec["fp"])
    result["checked"] = int(now)
    with _cache_lock:
        _cache[hid] = (now, result, rec["fp"])
    return result


# ------------------------------------------------------------------ the page's API
class AddBody(BaseModel):
    name: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9 ._-]{0,39}$")
    url: str = Field(min_length=8, max_length=200)
    fp: str = Field(pattern=r"^[0-9a-f]{64}$")


class ProbeBody(BaseModel):
    url: str = Field(min_length=8, max_length=200)


class PinBody(BaseModel):
    fp: str = Field(pattern=r"^[0-9a-f]{64}$")


def row(hid, rec, st):
    return {"id": hid, "name": rec["name"], "url": rec["url"], "fp": rec["fp"],
            "added": rec.get("added"), **st}


@router.get("/hosts")
def list_hosts(user: str = Depends(current_user)):
    recs = sorted(hosts.items(), key=lambda kv: kv[1]["name"].lower())
    futures = [(hid, rec, _pool.submit(status_of, hid, rec)) for hid, rec in recs]
    out = [row(hid, rec, f.result()) for hid, rec, f in futures]
    for x in out:
        x["remote"] = remote_match(x["url"])
    me = {"name": socket.gethostname(), "version": own_version()}
    try:
        import clockhealth
        c = clockhealth.info()
        me["clock"] = {"synced": c["synced"], "problem": c["problem"], "title": c["title"]}       # 6.67.0
    except Exception:
        me["clock"] = None
    for x in out:
        x["clock_off"] = isinstance(x.get("skew"), int) and abs(x["skew"]) > CLOCK_FAR
    newest = behind_marks(me, out)
    return {"self": me, "hosts": out, "newest": newest,
            "behind": sum(1 for x in [me, *out] if x.get("behind"))}


def forget_remote(rid):
    """6.68.0: after the clock of the remote machine `rid` was corrected, look at its Servers-page entry afresh next
    time (the cached look still has the old difference)."""
    for hid, rec in hosts.items():
        if remote_match(rec.get("url", "")) == rid:
            with _cache_lock:
                _cache.pop(hid, None)


def remote_match(url):
    """6.61.0: the id of the machine on the remote list (SSH bridge, `adminpanel-setup add-host`) whose address is this
    server's host name or address, or "". Only such a server can be updated from this page."""
    try:
        host = (urlsplit(url).hostname or "").lower().strip("[]")
        import remote
        for hid, rec in remote.hosts.items():
            if isinstance(rec, dict) and str(rec.get("address", "")).lower().strip("[]") == host and host:
                return hid
    except Exception:
        pass
    return ""


def behind_marks(me, rows):
    """6.52.0: the newest AdminPanel version known here (this server, the servers it lists, and this server's own
    update check), and on each row whether it runs an older one. Only versions like 6.52.0 count; a server that is
    down, or answers with something else, is never marked."""
    import updatecheck
    seen = [x.get("version") for x in [me, *rows]]
    try:
        seen.append(updatecheck.summary().get("latest"))
    except Exception:
        pass
    keys = [(updatecheck.vkey(v), v) for v in seen if updatecheck.vkey(v)]
    if not keys:
        return ""
    top_key, top = max(keys)
    for x in [me, *rows]:
        k = updatecheck.vkey(x.get("version"))
        x["behind"] = bool(k and k < top_key and x.get("status", "up") == "up")
    return top


@router.post("/probe")
def probe(body: ProbeBody, user: str = Depends(current_user)):
    """First step of adding a server: look at it and show its certificate fingerprint."""
    try:
        parse_url(body.url)
    except BadUrl as e:
        raise HTTPException(400, str(e))
    st = ask(body.url)
    if st["status"] == "down":
        raise HTTPException(502, f"Could not reach that server: {st.get('error', 'no answer')}")
    if st["status"] != "up":
        raise HTTPException(422, "That address answered, but it is not an AdminPanel server")
    return {"fp": st["fp"], "version": st["version"]}


@router.post("/hosts")
def add_host(body: AddBody, request: Request, user: str = Depends(current_user)):
    try:
        _, _, origin = parse_url(body.url)
    except BadUrl as e:
        raise HTTPException(400, str(e))
    if len(hosts.items()) >= MAX_HOSTS:
        raise HTTPException(409, f"At most {MAX_HOSTS} servers can be listed")
    for _hid, rec in hosts.items():
        if rec["url"] == origin:
            raise HTTPException(409, "That server is already in the list")
        if rec["name"].lower() == body.name.lower():
            raise HTTPException(409, "A server with that name is already in the list")
    st = ask(origin)
    if st["status"] == "down":
        raise HTTPException(502, f"Could not reach that server: {st.get('error', 'no answer')}")
    if st["status"] != "up":
        raise HTTPException(422, "That address answered, but it is not an AdminPanel server")
    if st["fp"] != body.fp:
        raise HTTPException(409, "The certificate is not the one you confirmed. Look at the server again")
    hid = uuid.uuid4().hex[:8]
    hosts[hid] = {"name": body.name, "url": origin, "fp": body.fp, "by": user, "added": int(time.time())}
    audit(user, request.client.host, "fleet_host_added", host=body.name, url=origin, fp=body.fp)
    return {"id": hid}


@router.post("/hosts/{hid}/pin")
def repin(hid: str, body: PinBody, request: Request, user: str = Depends(current_user)):
    """Accepts a new certificate for a listed server (after its certificate was renewed on purpose)."""
    if len(hid) != 8 or any(c not in "0123456789abcdef" for c in hid):
        raise HTTPException(404, "Unknown server")
    rec = hosts.get(hid)
    if rec is None:
        raise HTTPException(404, "Unknown server")
    st = ask(rec["url"])
    if st["status"] not in ("up", "cert_changed") or st.get("fp") != body.fp:
        raise HTTPException(409, "The certificate is not the one you confirmed. Look at the server again")
    old = rec["fp"]
    rec["fp"] = body.fp
    hosts[hid] = rec
    with _cache_lock:
        _cache.pop(hid, None)
    audit(user, request.client.host, "fleet_host_repinned", host=rec["name"], old_fp=old, fp=body.fp)
    return {"ok": True}


@router.delete("/hosts/{hid}")
def remove_host(hid: str, request: Request, user: str = Depends(current_user)):
    if len(hid) != 8 or any(c not in "0123456789abcdef" for c in hid):
        raise HTTPException(404, "Unknown server")
    rec = hosts.get(hid)
    if rec is None:
        raise HTTPException(404, "Unknown server")
    hosts.pop(hid, None)
    with _cache_lock:
        _cache.pop(hid, None)
    audit(user, request.client.host, "fleet_host_removed", host=rec["name"], url=rec["url"])
    return {"ok": True}
