"""Sign-in notices: tell the administrator about sign-ins worth knowing about.

This part has no web routes and imports nothing from auth (auth calls it), so the sign-in code can use it without
circular imports. The settings page and the test button are in signinnotice.py.

What counts: a sign-in from an address this account has not signed in from before, a sign-in with a recovery code, and
a lock-out after too many wrong attempts. 7.9.77: also a sign-in from a browser this account has not used before (such as
"Firefox on Windows", from the browser's own description), and every such sign-in is also an event for the phone app
(`signin_new`, unless switched off on the Alerts page), with a "Not me" button there that ends that session. Addresses are learned on every successful sign-in, also while the notices are
off, so switching them on does not make the first ordinary sign-in look new. The very first address an account ever signs
in from is learned without a notice. Messages go to every channel that is switched on (email, Telegram, WhatsApp) from a
background thread, so a slow mail server never delays a sign-in, and a failure is audited once and never blocks anyone.
"""
import re, socket, threading, time
from audit import audit
from store import PersistentDict

settings_store = PersistentDict("signin_notice")
known = PersistentDict("signin_known")           # user -> [[address, first seen, last seen (7.9.89)], ...]
known_devices = PersistentDict("signin_devices")  # 7.9.77: user -> [[browser, first seen, last seen (7.9.89)], ...]
DEFAULTS = {"enabled": False, "mode": "new", "lockout": True, "phone": True, "password_known": True}
MAX_KNOWN = 50
LOCKOUT_EVERY = 600                              # at most one lock-out message per account and address in ten minutes
_lock = threading.Lock()
_last_lockout = {}
_last_guess = {}                                 # 7.9.101: (account, address) -> when it was last told
CTRL = re.compile(r"[\x00-\x1f\x7f]")


def get():
    s = dict(DEFAULTS)
    s.update(settings_store.get("cfg") or {})
    if s["mode"] not in ("new", "all"):
        s["mode"] = "new"
    return s


def clean(text, n):
    return CTRL.sub(" ", str(text))[:n]


def device_of(agent):
    """7.9.77: a short, stable name for the browser and system ("Firefox on Windows"), from its User-Agent text; versions
    are left out, so an update of the browser is not a new device. Empty when it cannot tell."""
    a = str(agent or "")
    if not a:
        return ""
    sysname = next((n for k, n in (("Android", "Android"), ("iPhone", "iPhone"), ("iPad", "iPad"), ("Windows", "Windows"),
                                   ("CrOS", "ChromeOS"), ("Mac OS X", "macOS"), ("Macintosh", "macOS"), ("Linux", "Linux")) if k in a), "")
    browser = next((n for k, n in (("Edg/", "Edge"), ("OPR/", "Opera"), ("Firefox/", "Firefox"), ("FxiOS/", "Firefox"),
                                   ("CriOS/", "Chrome"), ("Chrome/", "Chrome"), ("Safari/", "Safari"), ("curl/", "curl")) if k in a), "")
    if not browser and not sysname:
        return clean(a.split("/")[0], 30) or ""
    return (browser or "A browser") + (" on " + sysname if sysname else "")


def learn_device(user, device):
    """Like learn(), for the browser: 'first', 'new', 'known', or '' when it cannot tell."""
    if not device:
        return ""
    return _learn(known_devices, user, device)


def _learn(store, user, value):
    """7.9.89: also notes when it was last seen (a third item; older lists have two)."""
    now = int(time.time())
    with _lock:
        lst = [list(x) for x in (store.get(user) or [])]
        for x in lst:
            if x[0] == value:
                if len(x) < 3 or now - x[2] >= 60:
                    x[2:] = [now]
                    store[user] = lst
                return "known"
        state = "first" if not lst else "new"
        store[user] = (lst + [[value, now, now]])[-MAX_KNOWN:]
        return state


history = PersistentDict("signin_history")       # 7.9.95: user -> [{t, ip, browser, new_address, new_browser, recovery, sid}]
HISTORY_DAYS, HISTORY_MAX = 90, 200


def remember(user, ip, browser, state, dstate, recovery, sid, now=None):
    """7.9.95: one line of the account's sign-in history (kept 90 days, at most 200 lines)."""
    now = int(now or time.time())
    row = {"t": now, "ip": clean(ip, 64), "browser": clean(browser, 60), "new_address": state == "new", "new_browser": dstate == "new" and state != "first",
           "first": state == "first", "recovery": bool(recovery), "sid": (sid or "")[:16]}
    with _lock:
        lst = [r for r in (history.get(user) or []) if isinstance(r, dict) and r.get("t", 0) >= now - HISTORY_DAYS * 86400]
        history[user] = (lst + [row])[-HISTORY_MAX:]


def recent(user, limit=50, current_sid=""):
    """7.9.95: the account's sign-ins, newest first: [{t, ip, browser, new_address, new_browser, first, recovery, session}],
    session 'this' (the asking browser's), 'active' (still signed in) or 'ended'."""
    import auth
    live = {k[:16] for k, _ in auth.sessions.items()}
    now = time.time()
    out = []
    for r in reversed(history.get(user) or []):
        if not isinstance(r, dict) or r.get("t", 0) < now - HISTORY_DAYS * 86400:
            continue
        sid = r.get("sid") or ""
        state = "this" if sid and sid == current_sid else "active" if sid in live else "ended"
        row = {k: r.get(k) for k in ("t", "ip", "browser", "new_address", "new_browser", "first", "recovery")} | {"session": state}
        if state == "active":
            row["id"] = sid            # 7.9.97: to end that session from the history
        out.append(row)
        if len(out) >= limit:
            break
    return out


failed_store = PersistentDict("signin_failed")   # 7.9.99: user -> [{t, ip, browser, kind, lock}]
FAILED_MAX, MERGE_GAP = 300, 3600


def remember_failure(user, ip, agent, kind, lock="", now=None):
    """7.9.99: a failed sign-in to an existing account. kind: 'password' (wrong password) or 'code' (the password was
    right, the code was wrong: someone has the password). lock: 'address' or 'account' when it started a lock-out.
    Kept 90 days, at most 300 per account."""
    now = int(now or time.time())
    row = {"t": now, "ip": clean(ip, 64), "browser": clean(device_of(agent or ""), 60), "kind": kind, "lock": lock}
    with _lock:
        lst = [r for r in (failed_store.get(user) or []) if isinstance(r, dict) and r.get("t", 0) >= now - HISTORY_DAYS * 86400]
        failed_store[user] = (lst + [row])[-FAILED_MAX:]
    if kind == "code":
        on_password_known(user, ip, row["browser"], agent)


GUESS_EVERY = 600                                # at most one alert per account and address in ten minutes


def on_password_known(user, ip, device="", agent="", now=None):
    """7.9.101: the right password with a wrong code. Someone has the password, so tell at once rather than in the
    weekly report: an event for the phones (signin_password_known, critical; it opens that account's sign-in history)
    and, when the sign-in notices are on, a message on every channel. Both can be switched off on the Alerts page
    ("Tell me at once when the right password comes with a wrong code"). At most one per account and address in ten
    minutes; never raises, never delays the sign-in. Returns True when it told."""
    try:
        cfg = get()
        if not cfg.get("password_known", True):
            return False
        u, a, dv = clean(user, 64), clean(ip, 64), clean(device, 40)
        now = now or time.time()
        with _lock:
            if now - _last_guess.get((u, a), 0) < GUESS_EVERY:
                return False
            _last_guess[(u, a)] = now
            for k in [k for k, t in _last_guess.items() if now - t > GUESS_EVERY]:
                del _last_guess[k]
        if cfg.get("phone", True):
            try:
                import mobileevents
                mobileevents.emit("signin_password_known", "critical", f"Someone has the password of {u}",
                                  f"The right password, but a wrong code, from {a}{', ' + dv if dv else ''}. The two-step code stopped it. "
                                  "Change the password now.", tkind="account", tname=u, screen="signins", params={"user": u, "ip": a, "device": dv})
            except Exception as e:
                audit("system", "-", "signin_notice_failed", error=("phone: " + str(e))[:200])
        if cfg["enabled"]:
            host = socket.gethostname()
            text = (f"Someone typed the right password for account {u} on the AdminPanel on {host}, but a wrong two-step code.\n\n"
                    f"Address: {a}\nTime: {clock()}\nBrowser: {dv or clean(agent, 100) or 'unknown'}\n\n"
                    "The code stopped them, but they have the password. If this was not you, change the password now "
                    "(Security page), and look at the account's failed attempts on the Panel access page.")
            _background(f"[{host}] AdminPanel: someone has the password of {u}", text)
        return True
    except Exception as e:
        try:
            audit("system", "-", "signin_notice_failed", error=str(e)[:200])
        except Exception:
            pass
        return False


def failed(user, limit=30, now=None):
    """7.9.99: the account's failed sign-ins, newest first. Attempts from the same address and browser, of the same kind,
    less than an hour apart, are one row: [{first, last, ip, browser, kind, count, locked}]."""
    now = now or time.time()
    rows = []
    for r in (failed_store.get(user) or []):
        if not isinstance(r, dict) or r.get("t", 0) < now - HISTORY_DAYS * 86400:
            continue
        last = rows[-1] if rows else None
        same = last and (last["ip"], last["browser"], last["kind"]) == (r.get("ip"), r.get("browser"), r.get("kind")) and r["t"] - last["last"] < MERGE_GAP
        if same:
            last["last"], last["count"] = r["t"], last["count"] + 1
            last["locked"] = last["locked"] or bool(r.get("lock"))
        else:
            rows.append({"first": r["t"], "last": r["t"], "ip": r.get("ip", ""), "browser": r.get("browser", ""), "kind": r.get("kind", "password"),
                         "count": 1, "locked": bool(r.get("lock"))})
    return list(reversed(rows))[:limit]


def end_session(account, sid):
    """7.9.97: end one session of the account, named by its id in the history (16 hex characters). True when ended.
    Only a session that belongs to that account and is in its history: an id from elsewhere ends nothing."""
    import auth
    if not (isinstance(sid, str) and len(sid) == 16 and all(c in "0123456789abcdef" for c in sid)):
        return False
    if not any(isinstance(r, dict) and r.get("sid") == sid for r in (history.get(account) or [])):
        return False
    hits = [k for k, v in auth.sessions.items() if k.startswith(sid) and isinstance(v, list) and v and v[0] == account]
    for k in hits:
        auth.sessions.delete_raw(k)
    return bool(hits)


def known_list(user):
    """7.9.89: {addresses, browsers}: [{value, first, last}], most recently seen first."""
    def rows(store):
        out = [{"value": x[0], "first": x[1], "last": x[2] if len(x) > 2 else x[1]} for x in (store.get(user) or []) if x]
        return sorted(out, key=lambda r: (-(r["last"] or 0), -(r["first"] or 0)))
    return {"addresses": rows(known), "browsers": rows(known_devices)}


def forget_one(user, kind, value):
    """7.9.89: forget one address or browser of the account; the next sign-in from it counts as new again. True when found."""
    store = known if kind == "address" else known_devices
    with _lock:
        lst = store.get(user) or []
        keep = [x for x in lst if x[0] != value]
        if len(keep) == len(lst):
            return False
        if keep:
            store[user] = keep
        else:
            store.pop(user, None)
        return True


def learn(user, ip):
    """Remember the address. Returns 'first' (account's first ever address), 'new' or 'known'."""
    return _learn(known, user, ip)


def clock():
    return time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime())


def send_all(subject, text, failed="signin_notice_failed"):
    """Send to every channel that is on. Returns the list of channel names that worked; raises nothing. failed: the name
    in the audit log when a channel does not take it."""
    import mailer, chatalerts
    done, errors = [], []
    mc = mailer.get()
    if mc["enabled"]:
        try:
            mailer.send(subject, text, mc)
            done.append("email")
        except mailer.MailError as e:
            errors.append("email: " + str(e))
    for name in chatalerts.enabled_channels():
        if not chatalerts.ready(name):
            continue
        try:
            chatalerts.send(name, subject + "\n\n" + text)
            done.append(name)
        except chatalerts.ChatError as e:
            errors.append(name + ": " + str(e))
    if errors:
        audit("system", "-", failed, error="; ".join(errors)[:300])
    return done


def _background(subject, text):
    threading.Thread(target=lambda: send_all(subject, text), name="signin-notice", daemon=True).start()


def phone_event(user, ip, device, sid, reasons):
    """7.9.77: the sign-in as an event for the phone app, with what "Not me" needs (the session's short id)."""
    import mobileevents
    u, a, dv = clean(user, 64), clean(ip, 64), clean(device, 40)
    mobileevents.emit("signin_new", "warning", f"New sign-in to {u}", f"From {a}{', ' + dv if dv else ''}: {'; '.join(reasons)}. "
                      "If this was not you, tap Not me to sign it out, then change the password.",
                      tkind="account", tname=u, screen="signin",
                      params={"session": sid if re.fullmatch(r"[0-9a-f]{16}", sid or "") else "", "user": u, "ip": a, "device": dv})


def on_login(user, ip, recovery=False, agent="", sid=""):
    """Called after a successful sign-in. sid: the first 16 characters of the session's stored key (7.9.77)."""
    try:
        state = learn(user, ip)
        device = device_of(agent)
        dstate = learn_device(user, device)
        try:
            remember(user, ip, device, state, dstate, recovery, sid)
        except Exception:
            pass
        cfg = get()
        reasons = []
        if recovery:
            reasons.append("a recovery code was used")
        if state == "new":
            reasons.append("from an address this account has not used before")
        if dstate == "new" and state != "first":
            reasons.append(f"from a browser this account has not used before ({device})")
        if reasons and cfg.get("phone", True):
            try:
                phone_event(user, ip, device, sid, reasons)
            except Exception as e:
                audit("system", "-", "signin_notice_failed", error=("phone: " + str(e))[:200])
        if not cfg["enabled"]:
            return
        if not reasons and cfg["mode"] == "all" and state != "first":
            reasons.append("sign-in")
        if not reasons:
            return
        host = socket.gethostname()
        u, a = clean(user, 64), clean(ip, 64)
        text = (f"Someone signed in to the AdminPanel on {host}.\n\nAccount: {u}\nAddress: {a}\nTime: {clock()}\n"
                f"Browser: {clean(agent, 100) or 'unknown'}\nWhy you are told: {'; '.join(reasons)}\n\n"
                "If this was not you, change the password and recovery codes now and end the other sessions on the Security page.")
        _background(f"[{host}] AdminPanel sign-in: {u} from {a}" + (" (recovery code)" if recovery else ""), text)
    except Exception as e:                       # a notice must never break signing in
        try:
            audit("system", "-", "signin_notice_failed", error=str(e)[:200])
        except Exception:
            pass


def on_lockout(user, ip, scope):
    """Called when a sign-in lock-out starts. scope is 'address' or 'account'."""
    try:
        cfg = get()
        if not (cfg["enabled"] and cfg["lockout"]):
            return
        key = (clean(user, 64), scope, ip if scope == "address" else "")
        now = time.time()
        with _lock:
            if now - _last_lockout.get(key, 0) < LOCKOUT_EVERY:
                return
            _last_lockout[key] = now
            for k in [k for k, t in _last_lockout.items() if now - t > LOCKOUT_EVERY]:
                del _last_lockout[k]
        host = socket.gethostname()
        u, a = clean(user, 64), clean(ip, 64)
        what = (f"too many wrong attempts for account {u} from {a}" if scope == "address"
                else f"too many wrong attempts for account {u} from many addresses together")
        text = (f"The AdminPanel on {host} has locked sign-in: {what}.\n\nTime: {clock()}\n\n"
                "The lock ends by itself after a few minutes. If you do not recognise this, someone may be guessing the password; "
                "check the Security page and the firewall.")
        _background(f"[{host}] AdminPanel sign-in locked: {u}", text)
    except Exception as e:
        try:
            audit("system", "-", "signin_notice_failed", error=str(e)[:200])
        except Exception:
            pass
