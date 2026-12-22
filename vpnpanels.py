"""7.9.75: the panel port of each server that joined this server's Quick VPN.

The hub links each joined server's panel (the web page's "open its panel", the phone's VPN screen). Until 7.9.75 it used
the hub's own port for every one of them, so a server whose panel listens on another port (moved with
`adminpanel-setup tls --port N`) got a link that went nowhere. Now each server has its own port, kept here by its
WireGuard public key (an administrator sets it on the hub's Quick VPN page; the joined server's own setup says to), and
the hub checks in the background that an AdminPanel answers there over the VPN, so the page can say when it does not.

The check is fleet.ask (GET /api/health over TLS, the answer capped, redirects never followed), at most one per server
every CHECK_EVERY seconds, in a thread: the page never waits for it."""
import threading, time
import fleet
from store import PersistentDict

ports = PersistentDict("vpn_panel_ports")        # public key -> port
CHECK_EVERY = 60                                  # seconds between checks of one server's panel
_seen = {}                                        # (address, port) -> (time, status)
_busy = set()
_lock = threading.Lock()
STATUSES = ("up", "down", "not_adminpanel", "checking")


def port_of(public_key, default):
    p = ports.get(public_key)
    return p if isinstance(p, int) and not isinstance(p, bool) and 1 <= p <= 65535 else default


def set_port(public_key, port):
    ports[public_key] = int(port)


def _check(addr, port):
    try:
        st = fleet.ask(f"https://{addr}:{port}/").get("status")
    except Exception:
        st = "down"
    st = "up" if st in ("up", "cert_changed") else st if st in STATUSES else "down"
    with _lock:
        _seen[(addr, port)] = (time.time(), st)
        _busy.discard((addr, port))


def status(addr, port, online=True, wait=False):
    """What the last check of https://addr:port found: up, down or not_adminpanel; checking while the first check runs;
    None for a server that is not connected (not checked). Starts a new check in the background when the last is old.
    wait=True (tests, and right after an administrator set the port) checks now."""
    if not online:
        return None
    key = (addr, port)
    with _lock:
        seen = _seen.get(key)
        fresh = seen is not None and time.time() - seen[0] < CHECK_EVERY
        start = not fresh and key not in _busy
        if start:
            _busy.add(key)
    if start:
        if wait:
            _check(addr, port)
        else:
            threading.Thread(target=_check, args=key, daemon=True).start()
    with _lock:
        seen = _seen.get(key)
    return seen[1] if seen else "checking"


def recheck(addr, port):
    with _lock:
        _seen.pop((addr, port), None)
    return status(addr, port, wait=True)
