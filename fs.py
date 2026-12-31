import asyncio, base64, errno, grp, logging, posixpath, pwd, re, secrets, shlex, socket, stat, threading, time
from contextlib import contextmanager
import json
from pathlib import Path
from typing import List
from urllib.parse import quote

import paramiko
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from audit import audit
from auth import current_user, sessions
import loginlock
from loginlock import ACCOUNT_MAX_FAILS, MAX_FAILS
from sshkeys import load_pkey

log = logging.getLogger("adminpanel.fs")

router = APIRouter(prefix="/api/fs")

KNOWN_HOSTS = Path("/var/lib/adminpanel/ssh_known_hosts")   # root-owned: the panel can read it, not change it
USER_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_.-]{0,31}")
IDLE = 15 * 60
MAX_PER_SESSION, MAX_TOTAL = 3, 8
MAX_UPLOAD = 500 * 1024 * 1024
MAX_EDIT = 256 * 1024
MAX_LIST = 5000
MAX_SCAN = 100000            # entries looked at in one folder, shown or not
MAX_LINKS = 300
ENV = {"PATH": "/usr/bin:/bin", "LC_ALL": "C"}

pool = {}                      # (panel session token, linux user) -> Conn
plock = threading.Lock()


class Conn:
    def __init__(self, client, user, home, token):
        self.client, self.user, self.home, self.token = client, user, home, token
        self.last = time.time()
        self.sudo = None             # 7.9.110: {"pw": the account's password or None (NOPASSWD), "server": sftp-server, "until": time}


# 7.9.110: sudo in the File manager. An account allowed to use sudo can turn it on with its own password: from then on
# the file manager's SFTP sessions and commands run through `sudo -S -k` on the server, so the account's sudo rules decide
# (an account that may not use sudo gets nothing, and the panel itself never runs anything as root for this). The
# password is kept in the panel's memory only, for this connection, at most SUDO_MAX seconds; it is never written to
# disk, a log, or a command line (it goes to sudo on its standard input). Turning it off, disconnecting, signing out or
# the connection going idle forgets it. Every audited file action says "(sudo)".
SUDO_MAX = 30 * 60
SFTP_SERVERS = ("/usr/lib/openssh/sftp-server", "/usr/libexec/openssh/sftp-server", "/usr/lib/ssh/sftp-server",
                "/usr/libexec/sftp-server", "/usr/lib/sftp-server")


def sudo_on(c):
    s = c.sudo
    if s and time.time() > s["until"]:
        c.sudo = None
    return c.sudo is not None


def who(c):
    """The account as the audit log names it."""
    return c.user + " (sudo)" if sudo_on(c) else c.user


def token_of(request):
    """Whose connections these are: the browser's session, or (7.9.129, mobilefiles.py) one paired phone."""
    ph = getattr(request.state, "phone", None)
    return "phone:" + ph["id"] if ph else request.cookies.get("session")


def token_live(token):
    if str(token).startswith("phone:"):
        try:
            import mobilefiles
            return mobilefiles.may_stay(token[6:])
        except Exception:
            return False
    return sessions.get(token) is not None


def close_phones():
    """Every phone's connection, at once: the switch was turned off."""
    with plock:
        conns = [pool.pop(k) for k in [k for k in pool if str(k[0]).startswith("phone:")]]
    for c in conns:
        try:
            c.client.close()
        except Exception:
            pass


def alive(c):
    t = c.client.get_transport()
    return t is not None and t.is_active()


def reaper():
    while True:
        time.sleep(30)
        now = time.time()
        with plock:
            dead = [k for k, c in pool.items()
                    if now - c.last > IDLE or not alive(c) or not token_live(c.token)]
            conns = [pool.pop(k) for k in dead]
        for c in conns:
            try:
                c.client.close()
            except Exception:
                pass


threading.Thread(target=reaper, daemon=True).start()


# ---------------- errors, names and paths ----------------

# 7.9.15: an SSH connection that refuses new channels (sshd's MaxSessions, usually 10, is reached), has dropped, or
# stopped answering is thrown away, so the next Connect makes a fresh one. Before, it stayed in the pool: every page
# said "Connect again", and Connect handed back the same full connection.
BROKEN = (EOFError, ConnectionError, paramiko.SSHException, socket.timeout, TimeoutError)
IO_TIMEOUT = 25                # seconds an SFTP request may wait for an answer (7.9.16: under nginx's 60, so the panel answers, not a 504)
OPEN_TIMEOUT = 15              # 7.9.16: seconds to open a session on the connection (paramiko's own default is an hour)


SFTPClient = paramiko.SFTPClient


def iter_dir(s, path):
    """7.9.20: a folder's entries, one READDIR request at a time (as paramiko's listdir_attr asks, but as a generator).
    paramiko's listdir_iter sends 50 requests at once and, at the end of the folder, leaves the other answers unread on
    the session; with OpenSSH 10's sftp-server (Kali) it then waited forever, and the next request on that session read
    a stale answer ("The operation failed")."""
    if not hasattr(s, "_request"):                  # a stand-in in the tests
        yield from s.listdir_iter(path)
        return
    from paramiko.sftp import CMD_OPENDIR, CMD_READDIR, CMD_CLOSE, CMD_HANDLE, CMD_NAME, SFTPError
    t, msg = s._request(CMD_OPENDIR, path)
    if t != CMD_HANDLE:
        raise SFTPError("Expected handle")
    handle = msg.get_binary()
    try:
        while True:
            try:
                t, msg = s._request(CMD_READDIR, handle)
            except EOFError:                        # the end of the folder
                return
            if t != CMD_NAME:
                raise SFTPError("Expected name response")
            for _ in range(msg.get_int()):
                filename, longname = msg.get_text(), msg.get_text()
                attr = paramiko.SFTPAttributes._from_msg(msg, filename, longname)
                if filename not in (".", ".."):
                    yield attr
    finally:
        try:
            s._request(CMD_CLOSE, handle)
        except Exception:
            pass


SFTP_WINDOW = 16 * 1048576     # 7.9.21: paramiko's 2 MB window made downloads wait for window updates (4 MB/s; 16 MB: ~27)


def open_channel(c, window=None):
    """A new session channel on the connection, given up on after OPEN_TIMEOUT."""
    t = c.client.get_transport()
    if t is None or not t.is_active():
        raise EOFError("connection closed")
    return t.open_session(timeout=OPEN_TIMEOUT, **({"window_size": window} if window else {}))


def new_sftp(c):
    """open_sftp() with time limits: opening the channel and every request after it. 7.9.110: with sudo on, the SFTP
    server is started through sudo, its password first on its standard input."""
    ch = open_channel(c, SFTP_WINDOW)
    su = c.sudo if sudo_on(c) else None
    try:
        ch.settimeout(IO_TIMEOUT)
        if su is None:
            ch.invoke_subsystem("sftp")
            return SFTPClient(ch)
        ch.exec_command("sudo -S -k " + su["server"])  # nosec B601: a fixed path from SFTP_SERVERS; no input of anyone's
        if su["pw"] is not None:
            ch.sendall((su["pw"] + "\n").encode())
        try:
            return SFTPClient(ch)
        except Exception:
            c.sudo = None                            # the password changed, or the account lost sudo
            raise HTTPException(409, "sudo stopped working for this account (its password or sudo rights may have changed), "
                                     "so it was turned off. Turn it on again.")
    except Exception:
        ch.close()
        raise


def drop(c):
    """Forget and close a broken connection."""
    with plock:
        for k in [k for k, v in pool.items() if v is c]:
            pool.pop(k, None)
    try:
        c.client.close()
    except Exception:
        pass


def fail(e):
    if isinstance(e, HTTPException):
        raise e
    if isinstance(e, (socket.timeout, TimeoutError)) or (isinstance(e, paramiko.SSHException) and "Timeout opening channel" in str(e)):
        raise HTTPException(409, "The SSH connection stopped answering. Connect again.")
    if isinstance(e, paramiko.ChannelException):
        raise HTTPException(409, "The SSH server refused another session on this connection, so it was closed. Connect again.")
    if isinstance(e, (EOFError, ConnectionError, paramiko.SSHException)):
        raise HTTPException(409, "Not connected as that account. Connect again.")
    if isinstance(e, FileNotFoundError):
        raise HTTPException(404, "Not found")
    if isinstance(e, PermissionError):
        raise HTTPException(403, "Permission denied")
    if isinstance(e, FileExistsError):
        raise HTTPException(409, "Already exists")
    if isinstance(e, NotADirectoryError):
        raise HTTPException(400, "That is not a folder")
    if isinstance(e, IsADirectoryError):
        raise HTTPException(400, "That is a folder")
    if isinstance(e, UnicodeError):
        raise HTTPException(400, "A name here is not valid UTF-8")
    if isinstance(e, OSError):
        if e.errno == errno.ENOSPC:
            raise HTTPException(507, "No space left on device")
        # 7.9.20: the SFTP server's own words, and the error in the panel's log (no paths or names: just its kind)
        said = str(e.args[0] if e.args and isinstance(e.args[0], str) else e.strerror or "")[:120]
        log.warning("File manager: %s %s", type(e).__name__, said)
        raise HTTPException(400, "The operation failed (it may already exist, or a folder may not be empty)" +
                            (f". The SSH server said: {said}" if said and said.lower() not in ("failure", "") else ""))
    log.warning("File manager: unexpected %s", type(e).__name__)
    raise HTTPException(500, "Unexpected error")


def clean(path):
    if not isinstance(path, str) or not path.startswith("/") or "\x00" in path or len(path) > 4096:
        raise HTTPException(400, "Invalid path")
    try:
        path.encode("utf-8")
    except UnicodeEncodeError:
        raise HTTPException(400, "Invalid path")
    p = posixpath.normpath(path)
    return "/" + p.lstrip("/") if p.startswith("//") else p


def check_name(name):
    try:
        n = len(name.encode("utf-8"))
    except UnicodeEncodeError:
        n = 0
    if not 0 < n <= 255 or name in (".", "..") or "/" in name or "\x00" in name:
        raise HTTPException(400, "Invalid name")
    return name


def conn_dep(request: Request, user: str, panel_user: str = Depends(current_user)):
    if not USER_RE.fullmatch(user):
        raise HTTPException(400, "Invalid account name")
    token = token_of(request)
    with plock:
        c = pool.get((token, user))
        if c is not None and not alive(c):
            pool.pop((token, user), None)
            c = None
    if c is None:
        raise HTTPException(409, "Not connected as that account. Connect again.")
    c.last = time.time()
    return c


@contextmanager
def sftp_for(c):
    try:
        s = new_sftp(c)
    except Exception as e:
        if isinstance(e, BROKEN):
            drop(c)
        fail(e)
    try:
        yield s
    except BROKEN:
        drop(c)
        raise
    finally:
        try:
            s.close()
        except Exception:
            pass


def real_path(s, p):
    """Follows symlinks on the server, so saving writes to the file itself and never replaces the link."""
    try:
        return clean(s.normalize(p))
    except Exception:
        return p


def exists(s, p):
    try:
        s.lstat(p)
        return True
    except FileNotFoundError:
        return False


def run(c, argv, timeout=840, limit=20000, plain=False):     # 7.9.16: under the 900 s nginx gives copy, move and delete
    # ssh hands this line to the account's LOGIN shell, which may not be a POSIX shell (fish, csh and
    # tcsh quote differently). Base64 uses only letters, digits, + / =, which every shell passes
    # through untouched, and /bin/sh then reads the real, shlex-quoted command from the pipe.
    script = " ".join(shlex.quote(a) for a in argv)
    cmd = "echo " + base64.b64encode(script.encode()).decode() + " | base64 -d | /bin/sh"
    su = c.sudo if sudo_on(c) and not plain else None     # plain (7.9.122): as the account itself, even with sudo on
    if su is not None:                               # 7.9.110: sudo reads the password, then /bin/sh the script, from stdin
        cmd = "sudo -S -k /bin/sh"
    feed = su is not None or len(cmd) > 100000       # 7.9.124: Linux takes at most 128 KB as one argument, so a long one
    if feed and su is None:                          # (hundreds of file names) goes on stdin too
        cmd = "/bin/sh"
    chan = None
    try:
        chan = open_channel(c)
        chan.settimeout(timeout)
        chan.exec_command(cmd)  # nosec B601: every argument is shlex-quoted, then base64-wrapped (see above), or sent on stdin
        stdin, out, err = chan.makefile_stdin("wb"), chan.makefile("rb"), chan.makefile_stderr("rb")
        if feed:
            stdin.write(((su["pw"] + "\n") if su is not None and su["pw"] is not None else "").encode() + script.encode() + b"\n")
            stdin.flush()
            chan.shutdown_write()
        stdin.close()
        out_t = out.read().decode("utf-8", "replace")[:limit]
        err_t = err.read().decode("utf-8", "replace")[:20000]
        if su is not None:                           # 7.9.120: not sudo's own password prompt in what is shown
            err_t = re.sub(r"^\[sudo\] password for [^:\n]*: ?", "", err_t)
        code = chan.recv_exit_status()
    except Exception as e:
        if isinstance(e, BROKEN):
            drop(c)
        fail(e)
    finally:
        if chan is not None:     # 7.9.15: always given back, so sessions do not pile up to sshd's MaxSessions
            try:
                chan.close()
            except Exception:
                pass
    return code, out_t, err_t


def kind_of(mode):
    return ("link" if stat.S_ISLNK(mode) else "dir" if stat.S_ISDIR(mode)
            else "file" if stat.S_ISREG(mode) else "other")


def uname(uid, cache):
    if uid not in cache:
        try:
            cache[uid] = pwd.getpwuid(uid).pw_name
        except KeyError:
            cache[uid] = str(uid)
    return cache[uid]


def gname(gid, cache):
    if gid not in cache:
        try:
            cache[gid] = grp.getgrgid(gid).gr_name
        except KeyError:
            cache[gid] = str(gid)
    return cache[gid]


def version_of(st):
    return f"{int(st.st_mtime or 0)}:{st.st_size or 0}"


def disposition(name):
    ascii_name = name.encode("ascii", "replace").decode()
    ascii_name = "".join("_" if (ch in '"\\?' or ord(ch) < 32 or ord(ch) == 127) else ch for ch in ascii_name)
    return f"attachment; filename=\"{ascii_name}\"; filename*=UTF-8''{quote(name)}"


# ---------------- signing in to an account ----------------

class ConnectBody(BaseModel):
    user: str = Field(pattern=r"^[A-Za-z_][A-Za-z0-9_.-]{0,31}$")
    password: str = Field(default="", max_length=256)
    private_key: str = Field(default="", max_length=16384)
    passphrase: str = Field(default="", max_length=256)


pending = {}                   # panel session token -> sign-ins still being made


@router.post("/connect")
def connect(body: ConnectBody, request: Request, panel_user: str = Depends(current_user)):
    token = token_of(request)
    if bool(body.password) == bool(body.private_key):
        raise HTTPException(400, "Enter either a password or a private key")
    if not KNOWN_HOSTS.exists():
        raise HTTPException(500, "The SSH host key file is missing (see the Terminal setup)")
    try:
        pw = pwd.getpwnam(body.user)
    except KeyError:
        pw = None
    if body.user == "root" or (pw is not None and pw.pw_uid == 0):
        raise HTTPException(403, "The root account can't be used here. Connect as your own account and turn on sudo.")

    with plock:
        have = pool.get((token, body.user))
        if have is not None and alive(have):
            have.last = time.time()
            return {"user": body.user, "home": have.home}
        # Sign-ins that are in progress count too, so simultaneous requests cannot all pass the limits.
        mine = sum(1 for k in pool if k[0] == token) + pending.get(token, 0)
        if mine >= MAX_PER_SESSION or len(pool) + sum(pending.values()) >= MAX_TOTAL:
            raise HTTPException(409, "Too many accounts are connected. Disconnect one first.")
        pending[token] = pending.get(token, 0) + 1
    try:
        return sign_in(body, request, panel_user, token, pw)
    finally:
        with plock:
            left = pending.get(token, 1) - 1
            if left > 0:
                pending[token] = left
            else:
                pending.pop(token, None)


def sign_in(body, request, panel_user, token, pw):
    ip = request.client.host
    streak = loginlock.key(ip, panel_user)
    left = loginlock.wait_left(streak)
    if left:                                # three wrong passwords in a row: the form makes you wait
        raise HTTPException(429, f"Too many wrong passwords. Wait {left} seconds before trying again.",
                            headers={"Retry-After": str(left)})
    pkey = load_pkey(body.private_key, body.passphrase) if body.private_key else None
    # One attempt is counted BEFORE the password is tried (and given back if it succeeds), so a
    # burst of simultaneous guesses cannot all pass the check, and a success never wipes the
    # failures that came before it.
    budgets = [(loginlock.key(ip, panel_user), MAX_FAILS),
               (loginlock.account_key(body.user), ACCOUNT_MAX_FAILS)]
    if not loginlock.reserve(budgets):
        raise HTTPException(429, "Too many failed attempts. Try again in a few minutes.")

    def rejected(msg):                      # the reservation stays: it is the failure
        tries, wait = loginlock.note_wrong(streak)
        audit(panel_user, ip, "fs_connect", target=body.user, ok=False)
        headers = {}
        if not msg.endswith("."):
            msg += "."
        if wait:
            msg += f" Wait {wait} seconds before trying again."
            headers["Retry-After"] = str(wait)
        elif tries:
            msg += f" {tries} {'try' if tries == 1 else 'tries'} left."
        # 403, not 401: a 401 means "your panel session has ended" and sends the browser to the main login page
        raise HTTPException(403, msg, headers=headers)

    # An account name that does not exist is NOT turned away here: it goes to the SSH server like any
    # other, so the time taken (and the message) cannot tell the two cases apart.
    client = paramiko.SSHClient()
    client.load_host_keys(str(KNOWN_HOSTS))
    client.set_missing_host_key_policy(paramiko.RejectPolicy())
    try:
        client.connect("127.0.0.1", port=22, username=body.user, password=body.password or None, pkey=pkey,
                       look_for_keys=False, allow_agent=False,
                       timeout=10, auth_timeout=20, banner_timeout=20)
    except paramiko.AuthenticationException:
        client.close()
        rejected("The server did not accept that key for this account" if pkey else "Wrong user name or password")
    except paramiko.SSHException as e:
        client.close()
        loginlock.refund(budgets)           # no password was judged, so this is not a failure
        raise HTTPException(502, f"Could not open a secure connection to the SSH server: {e}"[:200])
    except OSError:
        client.close()
        loginlock.refund(budgets)
        raise HTTPException(502, "The SSH server isn't reachable on this machine")

    loginlock.refund(budgets)               # success: this attempt is not a failure
    loginlock.note_right(streak)
    client.get_transport().set_keepalive(30)
    home = pw.pw_dir if pw is not None else "/"
    c = Conn(client, body.user, home, token)
    with plock:
        old = pool.pop((token, body.user), None)
        pool[(token, body.user)] = c
    if old is not None:
        try:
            old.client.close()
        except Exception:
            pass
    audit(panel_user, ip, "fs_connect", target=body.user, ok=True, method="key" if pkey else "password")
    return {"user": body.user, "home": home}


@router.get("/accounts")
def accounts(request: Request, panel_user: str = Depends(current_user)):
    token = token_of(request)
    with plock:
        return [{"user": c.user, "home": c.home, "sudo": sudo_on(c), "sudo_left": max(0, int(c.sudo["until"] - time.time())) if c.sudo else 0}
                for (t, _), c in pool.items() if t == token and alive(c)]


@router.post("/disconnect")
def disconnect(request: Request, user: str, panel_user: str = Depends(current_user)):
    token = token_of(request)
    with plock:
        c = pool.pop((token, user), None)
    if c is not None:
        try:
            c.client.close()
        except Exception:
            pass
    audit(panel_user, request.client.host, "fs_disconnect", target=user)
    return {"ok": True}


# ---------------- 7.9.110: sudo ----------------

def _exec(c, cmd, data=b"", timeout=30):
    """(exit code, stderr) of one fixed command, with data on its standard input (never on its command line)."""
    chan = None
    try:
        chan = open_channel(c)
        chan.settimeout(timeout)
        chan.exec_command(cmd)  # nosec B601: callers pass fixed commands only
        if data:
            chan.sendall(data)
        chan.shutdown_write()
        err = chan.makefile_stderr("rb").read().decode("utf-8", "replace")[:2000]
        chan.makefile("rb").read()
        return chan.recv_exit_status(), err
    except Exception as e:
        if isinstance(e, BROKEN):
            drop(c)
        fail(e)
    finally:
        if chan is not None:
            try:
                chan.close()
            except Exception:
                pass


class SudoBody(BaseModel):
    on: bool
    password: str = Field(default="", max_length=256)


@router.post("/sudo")
def sudo(body: SudoBody, request: Request, c: Conn = Depends(conn_dep), panel_user: str = Depends(current_user)):
    """Turns sudo on (with the account's own password, checked by sudo on the server) or off for this connection."""
    ip = request.client.host
    if not body.on:
        was = c.sudo is not None
        c.sudo = None
        if was:
            audit(panel_user, ip, "fs_sudo", target=c.user, on=False)
        return {"sudo": False, "sudo_left": 0}
    streak = loginlock.key(ip, panel_user)
    left = loginlock.wait_left(streak)
    if left:
        raise HTTPException(429, f"Too many wrong passwords. Wait {left} seconds before trying again.", headers={"Retry-After": str(left)})
    c.sudo = None                                    # turned on again: checked again
    code, out, _ = run(c, ["/bin/sh", "-c", "for p in " + " ".join(SFTP_SERVERS) + '; do [ -x "$p" ] && { echo "$p"; exit 0; }; done; exit 1'], timeout=20)
    server = out.strip() if code == 0 and out.strip() in SFTP_SERVERS else None
    if server is None:
        raise HTTPException(400, "This server's SFTP program was not found, so sudo can't be used in the file manager.")
    code, err = _exec(c, "sudo -n -k true")
    if code == 0:                                    # this account's sudo asks for no password
        pw = None
    else:
        low = err.lower()
        if "not in the sudoers" in low or "not allowed" in low or "may not run sudo" in low:
            audit(panel_user, ip, "fs_sudo", target=c.user, on=True, ok=False, why="not allowed")
            raise HTTPException(403, f"The account {c.user} may not use sudo on this server.")
        if not body.password:
            raise HTTPException(400, f"Enter the password of {c.user}.")
        budgets = [(loginlock.key(ip, panel_user), MAX_FAILS), (loginlock.account_key(c.user), ACCOUNT_MAX_FAILS)]
        if not loginlock.reserve(budgets):
            raise HTTPException(429, "Too many failed attempts. Try again in a few minutes.")
        code, err = _exec(c, "sudo -S -k true", (body.password + "\n").encode())
        low = err.lower()
        if code != 0:
            if "not in the sudoers" in low or "not allowed" in low or "may not run sudo" in low:
                loginlock.refund(budgets)
                audit(panel_user, ip, "fs_sudo", target=c.user, on=True, ok=False, why="not allowed")
                raise HTTPException(403, f"The account {c.user} may not use sudo on this server.")
            tries, wait = loginlock.note_wrong(streak)
            audit(panel_user, ip, "fs_sudo", target=c.user, on=True, ok=False, why="wrong password")
            msg = "sudo did not accept that password."
            if wait:
                msg += f" Wait {wait} seconds before trying again."
            elif tries:
                msg += f" {tries} {'try' if tries == 1 else 'tries'} left."
            raise HTTPException(403, msg, headers={"Retry-After": str(wait)} if wait else {})
        loginlock.refund(budgets)
        loginlock.note_right(streak)
        pw = body.password
    c.sudo = {"pw": pw, "server": server, "until": time.time() + SUDO_MAX}
    audit(panel_user, ip, "fs_sudo", target=c.user, on=True, ok=True, minutes=SUDO_MAX // 60)
    return {"sudo": True, "sudo_left": SUDO_MAX}


# ---------------- browsing ----------------

@router.get("/list")
def list_dir(path: str = "/", dirs_only: bool = False,
             c: Conn = Depends(conn_dep), panel_user: str = Depends(current_user)):
    p = clean(path)
    items, truncated, links = [], False, 0
    uc, gc = {}, {}
    try:
        with sftp_for(c) as s:
            scanned = 0
            for a in iter_dir(s, p):             # a generator: a folder with millions of files is not loaded whole
                scanned += 1
                if scanned > MAX_SCAN:
                    truncated = True
                    break
                mode = a.st_mode or 0
                kind = kind_of(mode)
                link_dir, target = False, ""
                if kind == "link" and links < MAX_LINKS:
                    links += 1
                    full = posixpath.join(p, a.filename)
                    try:
                        link_dir = stat.S_ISDIR(s.stat(full).st_mode or 0)
                    except Exception:
                        pass
                    try:
                        target = s.readlink(full) or ""
                    except Exception:
                        pass
                if dirs_only and not (kind == "dir" or link_dir):
                    continue
                if len(items) >= MAX_LIST:
                    truncated = True
                    break
                items.append({
                    "name": a.filename, "type": kind, "link_dir": link_dir, "target": target,
                    "size": a.st_size or 0, "mtime": a.st_mtime or 0,
                    "mode": stat.filemode(mode),
                    "owner": uname(a.st_uid, uc) if a.st_uid is not None else "",
                    "group": gname(a.st_gid, gc) if a.st_gid is not None else "",
                })
    except Exception as e:
        fail(e)
    free = None
    try:                                  # asked as the signed-in account, like everything else here
        code, text, _ = run(c, ["df", "-Pk", "--", p], timeout=10)
        if code == 0:
            free = int(text.strip().splitlines()[-1].split()[3]) * 1024
    except Exception:
        pass
    return {"path": p, "items": items, "truncated": truncated, "free": free}


@router.get("/info")
def info(path: str, size: bool = False,
         c: Conn = Depends(conn_dep), panel_user: str = Depends(current_user)):
    p = clean(path)
    target, link_dir = "", False
    try:
        with sftp_for(c) as s:
            a = s.lstat(p)
            mode = a.st_mode or 0
            kind = kind_of(mode)
            if kind == "link":
                try:
                    target = s.readlink(p) or ""
                except Exception:
                    pass
                try:
                    link_dir = stat.S_ISDIR(s.stat(p).st_mode or 0)
                except Exception:
                    pass
    except Exception as e:
        fail(e)
    out = {
        "path": p, "name": posixpath.basename(p) or "/", "type": kind, "link_dir": link_dir,
        "target": target, "size": a.st_size or 0, "mtime": a.st_mtime or 0,
        "mode_octal": format(mode & 0o7777, "04o"), "mode": stat.filemode(mode),
        "owner": uname(a.st_uid, {}) if a.st_uid is not None else "",
        "group": gname(a.st_gid, {}) if a.st_gid is not None else "",
    }
    if size and kind == "dir":
        code, text, _ = run(c, ["du", "-sb", "--", p], timeout=60)
        m = re.match(r"(\d+)", text)
        if m:
            out["dir_size"] = int(m.group(1))
    return out


# ---------------- downloading, reading and editing ----------------

def _open_file(c, p):
    """An open SFTP file for downloading: (sftp, file, size). Errors become the usual HTTP answers."""
    s = f = None
    try:
        s = new_sftp(c)
        st = s.stat(p)
        if not stat.S_ISREG(st.st_mode or 0):
            raise HTTPException(400, "Not a regular file")
        f = s.open(p, "rb")
        return s, f, st.st_size or 0
    except Exception as e:
        for x in (f, s):
            try:
                if x is not None:
                    x.close()
            except Exception:
                pass
        if isinstance(e, BROKEN):
            drop(c)
        fail(e)


def _stream(s, f, size, name):
    def gen():
        try:
            # 7.9.21: plain reads, one request after another: faster here than prefetch's 32 at once (the SSH server
            # is this machine, so a request costs no network round trip), and nothing is left unread if it stops early
            while True:
                chunk = f.read(262144)
                if not chunk:
                    break
                yield chunk
        finally:
            for x in (f, s):
                try:
                    x.close()
                except Exception:
                    pass

    return StreamingResponse(gen(), media_type="application/octet-stream", headers={
        "Content-Disposition": disposition(name),
        "Content-Length": str(size),
        "X-Content-Type-Options": "nosniff",
        "Cache-Control": "no-store",
    })


@router.get("/download")
def download(path: str, request: Request,
             c: Conn = Depends(conn_dep), panel_user: str = Depends(current_user)):
    p = clean(path)
    s, f, size = _open_file(c, p)
    audit(panel_user, request.client.host, "fs_download", target=who(c), path=p, bytes=size)
    return _stream(s, f, size, posixpath.basename(p))


# ---------------- one-time download links (6.47.1) ----------------
# For a download manager, or a file too big for the page to hold: a link that needs no sign-in cookie, so it works once,
# for one minute, for one file, from the address that asked for it, through the account connection that was open then.
# The person's role is checked again when it is used.
LINK_TTL = 60
dl_links = {}                   # token -> {panel_user, session, account, path, ip, exp}
llock = threading.Lock()


class LinkBody(BaseModel):
    path: str = Field(min_length=1, max_length=4096)


@router.post("/link")
def make_link(body: LinkBody, request: Request, user: str,
              c: Conn = Depends(conn_dep), panel_user: str = Depends(current_user)):
    p = clean(body.path)
    s, f, size = _open_file(c, p)                   # it must exist and be a regular file now
    for x in (f, s):
        try:
            x.close()
        except Exception:
            pass
    token = secrets.token_urlsafe(32)
    now = time.time()
    with llock:
        for k in [k for k, v in dl_links.items() if v["exp"] < now]:
            dl_links.pop(k, None)
        if len(dl_links) > 200:
            raise HTTPException(429, "Too many download links waiting. Try again in a minute.")
        dl_links[token] = {"panel_user": panel_user, "session": request.cookies.get("session"), "account": c.user, "path": p,
                        "ip": request.client.host, "exp": now + LINK_TTL}
    audit(panel_user, request.client.host, "fs_download_link", target=who(c), path=p, bytes=size)
    return {"url": f"/api/fs/get/{token}/{quote(posixpath.basename(p))}", "expires_in": LINK_TTL, "size": size}


@router.get("/get/{token}/{name}")
def use_link(token: str, name: str, request: Request):
    import auth, roles
    with llock:
        rec = dl_links.pop(token, None)                # once: a second try with the same link is refused
    if rec is None or rec["exp"] < time.time():
        raise HTTPException(404, "This download link has expired or was already used. Make a new one in the File manager.")
    if request.client.host != rec["ip"]:
        audit(rec["panel_user"], request.client.host, "fs_download_link_refused", reason="other address", path=rec["path"])
        raise HTTPException(403, "This download link was made for another address.")
    live = sessions.get(rec["session"]) if rec["session"] else None
    if not live or live[1] < time.time() or live[0] != rec["panel_user"]:
        raise HTTPException(401, "The panel sign-in that made this link has ended. Sign in again and make a new link.")
    if roles.role_of(auth.load_users().get(rec["panel_user"])) != "admin":
        raise HTTPException(403, "The person who made this link can no longer use the File manager.")
    with plock:
        c = pool.get((rec["session"], rec["account"]))
    if c is None or not alive(c):
        raise HTTPException(409, "The File manager is no longer connected to that account. Connect again and make a new link.")
    s, f, size = _open_file(c, rec["path"])
    audit(rec["panel_user"], request.client.host, "fs_download", target=who(c), path=rec["path"], bytes=size, via="link")
    return _stream(s, f, size, posixpath.basename(rec["path"]))


@router.get("/read")
def read_text(path: str, request: Request,
              c: Conn = Depends(conn_dep), panel_user: str = Depends(current_user)):
    p = clean(path)
    try:
        with sftp_for(c) as s:
            st = s.stat(p)
            if not stat.S_ISREG(st.st_mode or 0):
                raise HTTPException(400, "Not a regular file")
            if (st.st_size or 0) > MAX_EDIT:
                raise HTTPException(413, "File is too large to edit here (limit 256 KB)")
            with s.open(p, "rb") as f:
                data = f.read(MAX_EDIT + 1)
            real = real_path(s, p)
    except Exception as e:
        fail(e)
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        raise HTTPException(415, "Not a UTF-8 text file")
    if "\x00" in text:
        raise HTTPException(415, "Not a text file")
    audit(panel_user, request.client.host, "fs_read", target=who(c), path=p)
    safe = sudo_on(c)                                # 7.9.112: what saving it will do
    chk = checker(real) if safe else None
    return {"text": text, "version": version_of(st), "check": chk[1] if chk else "", "check_when": chk[0] if chk else "",
            "backup": True, "backups": store_of(c)[1]}


class WriteBody(BaseModel):
    path: str
    text: str = Field(max_length=MAX_EDIT)
    version: str
    force: bool = False                              # 7.9.112: save although its check failed (never for sudoers)
    keep: bool = False                               # 7.9.131: do not save when the old version can't be kept


# 7.9.112: editing as root, safely. With sudo on, saving a file that is not the account's own first keeps a copy of the
# old version in BACKUPS (outside the config folders, so nginx's sites-enabled/* or cron.d never load a copy), the last
# KEEP_COPIES per file. And files a mistake in which can lock you out or stop a service are checked before they count:
# - "pre": the new text is checked as a file of its own before it replaces the old one (sudoers, fstab, sshd_config);
# - "post": the program checks its whole configuration with the new text in place, and the old text is put back when
#   it fails (nginx, Apache, sshd_config.d). The service itself is not reloaded, so it never sees a broken file.
# A check that already failed before the change does not block it (it is said); fstab is blocked only by more errors.
BACKUPS = "/var/backups/adminpanel-edits"
KEEP_COPIES = 10


def checker(p):
    """(when, name, argv with "{}" for the file) for a file that has a check, else None."""
    if p == "/etc/sudoers" or p.startswith("/etc/sudoers.d/"):
        return "pre", "visudo -c", ["visudo", "-c", "-f", "{}"]
    if p == "/etc/fstab":
        return "pre", "findmnt --verify", ["findmnt", "--verify", "--tab-file", "{}"]
    if p == "/etc/ssh/sshd_config":
        return "pre", "sshd -t", ["sshd", "-t", "-f", "{}"]
    if p.startswith("/etc/ssh/sshd_config.d/"):
        return "post", "sshd -t", ["sshd", "-t"]
    if p.startswith("/etc/nginx/"):
        return "post", "nginx -t", ["nginx", "-t"]
    if p.startswith("/etc/apache2/"):
        return "post", "apache2ctl configtest", ["apache2ctl", "configtest"]
    if p.startswith("/etc/httpd/"):
        return "post", "httpd -t", ["httpd", "-t"]
    return None


def _check(c, argv, f):
    """(ok, problems text, ran): ran is False when the program is not on this server."""
    code, out, err = run(c, [a.replace("{}", f) if a == "{}" else a for a in argv], timeout=60)
    if code == 127 or (code != 0 and "command not found" in err):
        return True, "", False
    text = "\n".join(x for x in (out + "\n" + err).splitlines() if x.strip())
    return code == 0, text[-1500:], True


def _fstab_errors(text):
    m = re.search(r"(\d+) parse errors?, (\d+) errors?", text)
    return int(m.group(1)) + int(m.group(2)) if m else 1


# 7.9.120: versions of every file saved in the editor, not only system files saved with sudo. With sudo on they go to
# BACKUPS (root's); without, to the account's own VERSIONS folder in its home (0700, the account's only), so it can list,
# compare and restore them itself. The last KEEP_COPIES of each file are kept in each place.
VERSIONS = ".local/share/adminpanel-versions"


def store_of(c):
    """(letter, folder) of where a save now keeps the old version: s (system, with sudo) or p (personal)."""
    return ("s", BACKUPS) if sudo_on(c) else ("p", posixpath.join(c.home, VERSIONS))


def _backup(c, p):
    """A copy of the old version; its path, or "" when it could not be made."""
    _, where = store_of(c)
    if p.startswith(where + "/") or p.startswith(BACKUPS + "/"):
        return ""                                    # a kept version itself is not kept again
    name = p.lstrip("/").replace("/", "%") + "." + time.strftime("%Y%m%d-%H%M%S")
    script = ('umask 077; mkdir -p "$1" && chmod 700 "$1" && cp -p -- "$2" "$1/$3" && chmod 600 "$1/$3" && '
              'ls -1t "$1" | grep -F -- "$4." | tail -n +' + str(KEEP_COPIES + 1) + ' | while IFS= read -r f; do rm -f -- "$1/$f"; done')
    code, _, _ = run(c, ["/bin/sh", "-c", script, "sh", where, p, name, p.lstrip("/").replace("/", "%")], timeout=60)
    return f"{where}/{name}" if code == 0 else ""



@router.put("/write")
def write_text(body: WriteBody, request: Request,
               c: Conn = Depends(conn_dep), panel_user: str = Depends(current_user)):
    p = clean(body.path)
    try:
        data = body.text.encode("utf-8")
    except UnicodeEncodeError:
        raise HTTPException(400, "Text contains invalid characters")
    if len(data) > MAX_EDIT:
        raise HTTPException(413, "Text is too large (limit 256 KB)")
    backup, checked, note = "", "", ""
    try:
        with sftp_for(c) as s:
            p = real_path(s, p)
            st = s.stat(p)
            if not stat.S_ISREG(st.st_mode or 0):
                raise HTTPException(400, "Not a regular file")
            if version_of(st) != body.version:
                raise HTTPException(409, "The file changed since you opened it. Close and reopen it.")
            safe = sudo_on(c)
            chk = checker(p) if safe else None
            if chk and chk[1] == "visudo -c" and body.force:
                raise HTTPException(400, "A sudoers file is never saved unchecked: a mistake there can take away sudo.")
            if chk and body.force:
                chk, note = None, f"Saved without its check ({checker(p)[1]}), as asked."
            base_ok, base_text = True, ""
            if chk:                                  # the check as things are now
                base_ok, base_text, ran = _check(c, chk[2], p)
                if not ran:
                    note, chk = f"Not checked: {chk[1].split()[0]} is not on this server.", None
                elif not base_ok and chk[1] != "findmnt --verify":
                    note = f"{chk[1]} already found a problem before this change, so it did not stop this save:\n{base_text}"
                    chk = None
            backup = _backup(c, p)                   # 7.9.120: every save keeps the old version
            if body.keep and not backup:
                raise HTTPException(409, "Its old version could not be kept, so it was not changed")
            old = None
            if chk and chk[0] == "post":
                with s.open(p, "rb") as f:
                    old = f.read(MAX_EDIT * 4 + 1)
                if len(old) > MAX_EDIT * 4:
                    old, chk, note = None, None, f"Not checked with {chk[1]}: the old file is too large to put back."
            mode = (st.st_mode or 0o644) & 0o7777
            tmp = posixpath.join(posixpath.dirname(p), f".panel-{secrets.token_hex(4)}.tmp")
            try:
                with s.open(tmp, "wb") as f:
                    f.write(data)
                s.chmod(tmp, mode)
                if chk and chk[0] == "pre":
                    good, text, _ = _check(c, chk[2], tmp)
                    if not good and chk[1] == "findmnt --verify" and not base_ok and _fstab_errors(text) <= _fstab_errors(base_text):
                        good, note = True, "findmnt --verify found the same problems as before this change, so it did not stop this save."
                    if not good:
                        raise HTTPException(422, {"check": chk[1], "output": text, "force": chk[1] != "visudo -c",
                                                  "message": f"Not saved: {chk[1]} found a problem in the new text. The file is unchanged."})
                    checked = chk[1]
                new_uid = s.stat(tmp).st_uid
                if st.st_uid is not None and new_uid is not None and new_uid != st.st_uid:
                    raise PermissionError("a new file would be owned by someone else")
                s.posix_rename(tmp, p)
            except PermissionError:
                try:
                    s.remove(tmp)
                except Exception:
                    pass
                with s.open(p, "wb") as f:      # read-only folder, or the owner would change: write in place
                    f.write(data)
            except Exception:
                try:
                    s.remove(tmp)
                except Exception:
                    pass
                raise
            if chk and chk[0] == "post":
                good, text, _ = _check(c, chk[2], p)
                if not good:
                    with s.open(p, "wb") as f:       # put the old text back, as it was
                        f.write(old)
                    st_back = s.stat(p)
                    audit(panel_user, request.client.host, "fs_write", target=who(c), path=p, bytes=len(data), ok=False, check=chk[1])
                    raise HTTPException(422, {"check": chk[1], "output": text, "force": True, "version": version_of(st_back),
                                              "message": f"Not saved: {chk[1]} found a problem with the new text, so the old text was put back."})
                checked = chk[1]
            st2 = s.stat(p)
    except Exception as e:
        fail(e)
    audit(panel_user, request.client.host, "fs_write", target=who(c), path=p, bytes=len(data), **({"backup": backup} if backup else {}),
          **({"check": checked} if checked else {}), **({"forced": True} if body.force else {}))
    return {"ok": True, "version": version_of(st2), "backup": backup, "checked": checked, "note": note,
            "reload": reload_of(p) if checked and sudo_on(c) else None}


def keep_versions(c, paths):
    """7.9.124: the account's own versions of these files, as saving in the editor keeps them (never with sudo); the paths
    kept. Only ordinary files: a link or a folder is not kept."""
    where, stamp, kept = posixpath.join(c.home, VERSIONS), time.strftime("%Y%m%d-%H%M%S"), []
    script = ('umask 077; d="$1"; shift; mkdir -p "$d" && chmod 700 "$d" || exit 1; while [ $# -gt 1 ]; do '
              'if [ -f "$1" ] && [ ! -L "$1" ] && cp -p -- "$1" "$d/$2.' + stamp + '" && chmod 600 "$d/$2.' + stamp + '"; then echo ok; '
              'ls -1t "$d" | grep -F -- "$2." | tail -n +' + str(KEEP_COPIES + 1) + ' | while IFS= read -r f; do rm -f -- "$d/$f"; done; '
              'else echo no; fi; shift 2; done; exit 0')
    args = [x for p in paths for x in (p, p.lstrip("/").replace("/", "%"))]
    code, out, _ = run(c, ["/bin/sh", "-c", script, "sh", where] + args, timeout=300, plain=True)
    said = out.split()
    if code == 0 and len(said) == len(paths):
        kept = [p for p, s in zip(paths, said) if s == "ok"]
    return kept


# ---------------- 7.9.113: earlier versions ----------------
# The copies 7.9.112 keeps in BACKUPS before a system file is saved with sudo: listed for one file, compared with the file
# as it is now (difflib, on the panel), and read so the editor can put one back. Putting one back is an ordinary save,
# so it is checked like any other and the version it replaces is kept too. BACKUPS is root's only: sudo is needed.
STAMP_RE = re.compile(r"^\d{8}-\d{6}$")
VID_RE = re.compile(r"^[sp]\d{8}-\d{6}$")             # 7.9.120: s (with sudo, BACKUPS) or p (the account's own) + stamp


def _copies_of(c, p):
    """Both places (the system one only with sudo), newest first: [{id, when, size, where}]."""
    enc = p.lstrip("/").replace("/", "%")
    script = 'for d in "$@"; do (cd "$d" 2>/dev/null && for f in "$0".*; do [ -f "$f" ] && echo "$d $(stat -c "%s" -- "$f") $f"; done); done; exit 0'
    places = [("p", posixpath.join(c.home, VERSIONS))] + ([("s", BACKUPS)] if sudo_on(c) else [])
    code, out, err = run(c, ["/bin/sh", "-c", script, enc] + [d for _, d in places], timeout=30)
    letter = {d: k for k, d in places}
    rows = []
    for ln in out.splitlines():
        for d, k in letter.items():
            if ln.startswith(d + " "):
                size, _, name = ln[len(d) + 1:].partition(" ")
                stamp = name[len(enc) + 1:] if name.startswith(enc + ".") else ""
                if size.isdigit() and STAMP_RE.match(stamp):
                    when = int(time.mktime(time.strptime(stamp, "%Y%m%d-%H%M%S")))
                    rows.append({"id": k + stamp, "when": when, "size": int(size), "where": "system" if k == "s" else "yours"})
                break
    return enc, sorted(rows, key=lambda r: (r["id"][1:], r["id"][0]), reverse=True)


def _resolve(c, path):
    p = clean(path)
    try:
        with sftp_for(c) as s:
            return real_path(s, p)
    except Exception as e:
        fail(e)


def _text_of(c, path, limit):
    try:
        with sftp_for(c) as s:
            with s.open(path, "rb") as f:
                data = f.read(limit + 1)
    except Exception as e:
        fail(e)
    if len(data) > limit:
        raise HTTPException(413, "That version is too large to show here")
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        raise HTTPException(415, "That version is not UTF-8 text")
    return text


@router.get("/history")
def history(path: str, c: Conn = Depends(conn_dep), panel_user: str = Depends(current_user)):
    """The kept versions of a file, newest first: [{id, when, size, where}] (where: yours, or system with sudo)."""
    p = _resolve(c, path)
    _, rows = _copies_of(c, p)
    return {"path": p, "copies": rows, "where": store_of(c)[1], "yours": posixpath.join(c.home, VERSIONS), "system": BACKUPS,
            "sudo": sudo_on(c), "keep": KEEP_COPIES}


def _copy_path(c, path, cid):
    if not VID_RE.match(cid or ""):
        raise HTTPException(400, "Not a kept version")
    p = _resolve(c, path)
    enc, rows = _copies_of(c, p)
    if not any(r["id"] == cid for r in rows):
        raise HTTPException(404, "That version is no longer kept" + ("" if sudo_on(c) or cid[0] == "p" else " (versions kept with sudo need sudo)"))
    return p, f"{BACKUPS if cid[0] == 's' else posixpath.join(c.home, VERSIONS)}/{enc}.{cid[1:]}"


@router.get("/history/copy")
def history_copy(path: str, id: str, request: Request, c: Conn = Depends(conn_dep), panel_user: str = Depends(current_user)):
    """The text of one kept version, to put back in the editor."""
    p, cp = _copy_path(c, path, id)
    text = _text_of(c, cp, MAX_EDIT)
    audit(panel_user, request.client.host, "fs_history_read", target=who(c), path=p, version=id)
    return {"path": p, "id": id, "text": text}


@router.get("/history/diff")
def history_diff(path: str, id: str, against: str = "", c: Conn = Depends(conn_dep), panel_user: str = Depends(current_user)):
    """That version against the file as it is now (or, 7.9.120, against another kept version), side by side: hunks of rows
    {op: same|del|add|chg, a, b, an, bn} (a and an: that version; b and bn: now, or the other one), 3 lines around each change."""
    import difflib
    p, cp = _copy_path(c, path, id)
    other = _copy_path(c, path, against)[1] if against else p
    old, new = _text_of(c, cp, MAX_EDIT * 4).splitlines(), _text_of(c, other, MAX_EDIT * 4).splitlines()
    hunks, added, removed = [], 0, 0
    for group in difflib.SequenceMatcher(None, old, new, autojunk=False).get_grouped_opcodes(3):
        rows = []
        for tag, i1, i2, j1, j2 in group:
            if tag == "equal":
                rows += [{"op": "same", "a": old[i], "b": new[j], "an": i + 1, "bn": j + 1} for i, j in zip(range(i1, i2), range(j1, j2))]
                continue
            removed += i2 - i1
            added += j2 - j1
            for k in range(max(i2 - i1, j2 - j1)):
                i, j = i1 + k, j1 + k
                a = old[i] if i < i2 else None
                b = new[j] if j < j2 else None
                rows.append({"op": "chg" if a is not None and b is not None else "del" if a is not None else "add",
                             "a": a, "b": b, "an": i + 1 if a is not None else None, "bn": j + 1 if b is not None else None})
        hunks.append(rows)
        if sum(len(h) for h in hunks) > 4000:
            break
    return {"path": p, "id": id, "against": against, "same": not hunks, "added": added, "removed": removed, "hunks": hunks}


# ---------------- 7.9.114: finding files ----------------
# find below a folder, by name, kind, size and age, as the connected account (or root, with sudo). It stays on the
# folder's own disk unless asked, never looks in /proc, /sys, /dev or /run, skips hidden files and folders unless asked,
# never follows links, gives up after FIND_SECONDS, and shows the first FIND_MOST matches. Folders it may not read are
# counted, not listed.
FIND_MOST = 1000
FIND_SECONDS = 60
FIND_BYTES = 600000


class FindBody(BaseModel):
    path: str
    name: str = Field(default="", max_length=200)
    kind: str = Field(default="any", pattern=r"^(any|file|dir)$")
    min_size: int = Field(default=0, ge=0, le=2**50)
    max_size: int = Field(default=0, ge=0, le=2**50)      # 0: no limit
    newer_days: float = Field(default=0, ge=0, le=36500)  # changed in the last ... days (0: any time)
    older_days: float = Field(default=0, ge=0, le=36500)  # not changed for ... days
    hidden: bool = False
    other_disks: bool = False
    empty: bool = False                                  # empty files and folders only
    contains: str = Field(default="", max_length=200)    # 7.9.118: text inside the file (files only, not binary ones)
    match_case: bool = False


def find_argv(p, b):
    """The find command for a search: a list, run without a shell of its own."""
    if "/" in b.name or "\0" in b.name:
        raise HTTPException(400, "The name can't contain /. Search a folder, then narrow by name.")
    if b.max_size and b.min_size > b.max_size:
        raise HTTPException(400, "The smallest size is bigger than the largest")
    if b.newer_days and b.older_days and b.older_days >= b.newer_days:
        raise HTTPException(400, "Nothing can be both changed in the last and not changed for those days")
    argv = ["timeout", str(FIND_SECONDS), "find", "-P", p]
    if not b.other_disks:
        argv.append("-xdev")
    prune = ["(", "-path", "/proc", "-o", "-path", "/sys", "-o", "-path", "/dev", "-o", "-path", "/run"]
    if not b.hidden:
        prune += ["-o", "(", "-name", ".*", "!", "-path", p, ")"]
    argv += prune + [")", "-prune", "-o"]
    tests = []
    if b.name:
        glob = b.name if any(ch in b.name for ch in "*?[") else f"*{b.name}*"
        tests += ["-iname", glob]
    if b.kind == "file":
        tests += ["-type", "f"]
    elif b.kind == "dir":
        tests += ["-type", "d"]
    if b.empty:
        tests += ["-empty"]
    if b.min_size:
        tests += ["-size", f"+{b.min_size - 1}c"]
    if b.max_size:
        tests += ["-size", f"-{b.max_size + 1}c"]
    if b.newer_days:
        tests += ["-mmin", f"-{max(1, int(b.newer_days * 1440))}"]
    if b.older_days:
        tests += ["-mmin", f"+{int(b.older_days * 1440)}"]
    tests += ["!", "-path", p]                      # not the folder itself
    if b.contains:                                   # 7.9.118: files only, and not the very big ones
        if b.kind == "dir":
            raise HTTPException(400, "Folders have no text inside: choose Files")
        tests += ["-type", "f", "-size", f"-{GREP_MAX_FILE + 1}c"]
        return argv + ["("] + tests + [")", "-print0"]
    return argv + ["("] + tests + [")", "-printf", "%y\\t%s\\t%T@\\t%u\\t%p\\0"]


# 7.9.118: searching inside files. find picks the files (as above, files only, at most GREP_MAX_FILE each), grep looks in
# them for the text as it is (never a pattern), skips binary files, and gives at most GREP_PER_FILE lines of each.
GREP_MAX_FILE = 10 * 1024 * 1024
GREP_PER_FILE = 5
GREP_FILES = 500


def _grep(c, p, body, request, panel_user):
    find = find_argv(p, body)[2:]                  # find ... -print0, without its own timeout (added below)
    grep = ["grep", "-I", "-Z", "-n", "-H", "-F", "-m", str(GREP_PER_FILE)] + ([] if body.match_case else ["-i"])
    script = ('p="$1"; shift; { { timeout ' + str(FIND_SECONDS) + ' "$@" | xargs -0 -r ' + " ".join(grep) + ' -e "$p" --; } 2>&1 1>&3 3>&- '
              '| grep -c . >&2; } 3>&1 | head -c ' + str(FIND_BYTES) + "; exit 0")
    t0 = time.time()
    code, out, err = run(c, ["/bin/sh", "-c", script, "sh", body.contains] + find, timeout=FIND_SECONDS + 30, limit=FIND_BYTES + 1000)
    took = round(time.time() - t0, 1)
    files, order, matches, more = {}, [], 0, len(out) >= FIND_BYTES
    for ln in out.split("\n"):
        path, z, rest = ln.partition("\0")
        if not z:
            continue
        num, _, text = rest.partition(":")
        if not num.isdigit():
            continue
        if path not in files:
            if len(order) >= GREP_FILES:
                more = True
                break
            d, _, n = path.rpartition("/")
            files[path] = {"path": path, "dir": d or "/", "name": n, "type": "file", "matches": []}
            order.append(path)
        files[path]["matches"].append({"line": int(num), "text": text[:300]})
        matches += 1
    denied = int(err.strip().splitlines()[-1]) if err.strip() and err.strip().splitlines()[-1].isdigit() else 0
    audit(panel_user, request.client.host, "fs_find", target=who(c), path=p, contains=len(body.contains), found=len(order))
    return {"path": p, "items": [files[x] for x in order], "matches": matches, "more": more, "denied": denied, "contains": body.contains,
            "timed_out": took >= FIND_SECONDS - 1, "seconds": took, "most": GREP_FILES, "per_file": GREP_PER_FILE}


@router.post("/find")
def find(body: FindBody, request: Request, c: Conn = Depends(conn_dep), panel_user: str = Depends(current_user)):
    """{path, items: [{path, dir, name, type, size, mtime, owner}], more, denied, timed_out, seconds}; with contains (7.9.118):
    items are [{path, dir, name, type, matches: [{line, text}]}], plus matches and per_file."""
    p = clean(body.path)
    if body.contains:
        if "\n" in body.contains or "\0" in body.contains:
            raise HTTPException(400, "Search for text on one line")
        return _grep(c, p, body, request, panel_user)
    argv = find_argv(p, body)
    # matches on stdout (cut at FIND_BYTES), the number of folders it could not read on stderr
    script = '{ "$@" 2>&1 1>&3 3>&- | grep -c . >&2; } 3>&1 | head -c ' + str(FIND_BYTES) + "; exit 0"
    t0 = time.time()
    code, out, err = run(c, ["/bin/sh", "-c", script, "sh"] + argv, timeout=FIND_SECONDS + 30, limit=FIND_BYTES + 1000)
    took = round(time.time() - t0, 1)
    items, more = [], False
    recs = out.split("\0")
    tail_cut = len(out) >= FIND_BYTES                # the last record may be cut short
    for i, rec in enumerate(recs):
        if not rec or (tail_cut and i == len(recs) - 1):
            continue
        f = rec.split("\t", 4)
        if len(f) != 5 or not f[1].isdigit():
            continue
        y, size, mt, owner, path = f
        if len(items) >= FIND_MOST:
            more = True
            break
        d, _, n = path.rpartition("/")
        items.append({"path": path, "dir": d or "/", "name": n, "type": {"d": "dir", "f": "file", "l": "link"}.get(y, "other"),
                      "size": int(size), "mtime": int(float(mt)) if mt.replace(".", "", 1).isdigit() else 0, "owner": owner})
    more = more or tail_cut
    denied = int(err.strip().splitlines()[-1]) if err.strip() and err.strip().splitlines()[-1].isdigit() else 0
    timed_out = took >= FIND_SECONDS - 1
    audit(panel_user, request.client.host, "fs_find", target=who(c), path=p, name=body.name[:80], found=len(items))
    return {"path": p, "items": items, "more": more, "denied": denied, "timed_out": timed_out, "seconds": took, "most": FIND_MOST}


# ---------------- 7.9.115: what is using space ----------------
# du of a folder's direct contents (files and folders, hidden ones too), biggest first, with the disk it is on. Like Find
# it stays on that disk unless asked, never follows links, and gives up after USAGE_SECONDS (then what was measured so far
# is shown, marked partial). Folders it may not read are counted; with sudo it reads them too.
# Folders Delete never takes, even with sudo: SYSTEM_DIRS, and any folder right inside one of these (/var/lib/dpkg,
# /etc/ssh, /usr/lib/x86_64-linux-gnu, /var/cache ...). Files there, and anything deeper, can still be deleted.
NEEDED_PARENTS = {"/", "/etc", "/usr", "/var", "/var/lib", "/boot", "/usr/lib", "/usr/share", "/usr/local", "/lib", "/lib64", "/snap"}


def needed_dir(p, is_dir):
    return p in SYSTEM_DIRS or (is_dir and posixpath.dirname(p) in NEEDED_PARENTS)


def _needed_dirs(c, paths):
    out = [p for p in paths if p in SYSTEM_DIRS]
    rest = [p for p in paths if p not in SYSTEM_DIRS and posixpath.dirname(p) in NEEDED_PARENTS]
    if rest and not out:
        with sftp_for(c) as sf:
            for p in rest:
                try:
                    if stat.S_ISDIR(sf.lstat(p).st_mode or 0):
                        out.append(p)
                except IOError:
                    pass
    return out


USAGE_SECONDS = 120
USAGE_MOST = 300


@router.get("/usage")
def usage(path: str, request: Request, other_disks: bool = False, c: Conn = Depends(conn_dep), panel_user: str = Depends(current_user)):
    """{path, total, items: [{name, path, size, type}] biggest first, more, denied, partial, seconds, disk: {size, used, avail, mount}}."""
    p = clean(path)
    du = ["timeout", str(USAGE_SECONDS), "du", "-P", "-a", "-d", "1", "-B1", "-0"] + ([] if other_disks else ["-x"]) + ["--", p]
    script = '{ "$@" 2>&1 1>&3 3>&- | grep -c . >&2; } 3>&1 | head -c 4000000; exit 0'
    t0 = time.time()
    code, out, err = run(c, ["/bin/sh", "-c", script, "sh"] + du, timeout=USAGE_SECONDS + 30, limit=4001000)
    took = round(time.time() - t0, 1)
    total, items = None, []
    for rec in out.split("\0"):
        size, _, q = rec.partition("\t")
        if not size.isdigit() or not q:
            continue
        if q == p or q.rstrip("/") == p.rstrip("/"):
            total = int(size)
            continue
        items.append({"name": q.rpartition("/")[2], "path": q, "size": int(size)})
    if total is None and not items:
        raise HTTPException(400, "That folder could not be measured")
    types = {}
    try:                                             # what each one is, from the listing (one folder, quick)
        with sftp_for(c) as sf:
            for a in sf.listdir_attr(p):
                types[a.filename] = kind_of(a.st_mode or 0)
    except Exception:
        pass
    for it in items:
        it["type"] = types.get(it["name"], "other")
    items.sort(key=lambda x: (-x["size"], x["name"]))
    more = len(items) > USAGE_MOST
    partial = total is None
    if total is None:
        total = sum(x["size"] for x in items)
    disk = None
    code, out, _ = run(c, ["df", "-P", "-B1", "--", p], timeout=20)
    rows = [ln.split() for ln in out.splitlines()[1:] if ln.strip()]
    if rows and len(rows[-1]) >= 6 and all(x.isdigit() for x in rows[-1][1:4]):
        r = rows[-1]
        disk = {"size": int(r[1]), "used": int(r[2]), "avail": int(r[3]), "mount": " ".join(r[5:])}
    denied = int(err.strip().splitlines()[-1]) if err.strip() and err.strip().splitlines()[-1].isdigit() else 0
    audit(panel_user, request.client.host, "fs_usage", target=who(c), path=p)
    return {"path": p, "total": total, "items": items[:USAGE_MOST], "more": more, "denied": denied, "partial": partial,
            "seconds": took, "disk": disk, "system": sorted(x["path"] for x in items if needed_dir(x["path"], x["type"] == "dir"))}


# ---------------- 7.9.116: reload after a safe save ----------------
# After a checked save (7.9.112) of a service's configuration, the editor offers to make the service use it: the check
# runs once more, then `systemctl reload` (never restart, so connections stay), then the service is watched for a few
# seconds. If it did not stay up, or the reload failed, it says so with the service's last log lines. For fstab it is
# `systemctl daemon-reload`, so systemd reads the new mounts (nothing is mounted or unmounted). With sudo only.
RELOADS = {"nginx -t": ("nginx", ["nginx.service"]), "apache2ctl configtest": ("Apache", ["apache2.service"]),
           "httpd -t": ("Apache", ["httpd.service"]), "sshd -t": ("SSH", ["ssh.service", "sshd.service"]),
           "findmnt --verify": ("systemd", [])}
WATCH_SECONDS = 5


def reload_of(p):
    """{name, what} for a file whose service can be reloaded after saving it, else None."""
    chk = checker(p)
    if not chk or chk[1] not in RELOADS:
        return None
    name, units = RELOADS[chk[1]]
    return {"name": name, "what": "daemon-reload" if not units else "reload"}


def _unit_state(c, unit):
    code, out, _ = run(c, ["systemctl", "show", "-p", "LoadState", "-p", "ActiveState", "-p", "SubState", "--", unit], timeout=20)
    kv = dict(ln.split("=", 1) for ln in out.splitlines() if "=" in ln)
    return kv.get("LoadState", ""), kv.get("ActiveState", ""), kv.get("SubState", "")


def _log_tail(c, unit, since):
    code, out, err = run(c, ["journalctl", "-u", unit, "--since", f"@{int(since) - 2}", "-n", "20", "--no-pager", "-o", "short-iso"], timeout=30)
    return out.strip()[-4000:] if code == 0 else ""


class ReloadBody(BaseModel):
    path: str


@router.post("/reload")
def reload_service(body: ReloadBody, request: Request, c: Conn = Depends(conn_dep), panel_user: str = Depends(current_user)):
    """{ok, unit, state, message, log}."""
    if not sudo_on(c):
        raise HTTPException(403, "Reloading a service needs sudo: turn it on first.")
    p = _resolve(c, body.path)
    chk = checker(p)
    if not chk or chk[1] not in RELOADS:
        raise HTTPException(400, "Saving this file does not need a reload")
    name, units = RELOADS[chk[1]]
    ok, text, ran = _check(c, chk[2], p)          # once more: the file may have been saved without its check
    if ran and not ok:
        if chk[1] == "findmnt --verify":
            pass                                     # fstab: the check is advice; daemon-reload reads it as it is
        else:
            raise HTTPException(422, {"check": chk[1], "output": text, "message": f"Not reloaded: {chk[1]} finds a problem, so {name} keeps its old settings."})
    ip = request.client.host
    if not units:
        code, out, err = run(c, ["systemctl", "daemon-reload"], timeout=60)
        audit(panel_user, ip, "fs_reload", target=who(c), path=p, unit="daemon-reload", ok=(code == 0))
        if code != 0:
            raise HTTPException(400, _why(err) or "systemctl daemon-reload failed")
        return {"ok": True, "unit": "", "state": "", "log": "",
                "message": "systemd has read the new fstab. Nothing was mounted or unmounted: that happens at the next boot, or with mount."}
    unit = ""
    for u in units:
        load, active, sub = _unit_state(c, u)
        if load == "loaded":
            unit = u
            break
    if not unit:
        raise HTTPException(400, f"{name} is not installed as a service here ({' or '.join(units)})")
    load, active, sub = _unit_state(c, unit)
    if active != "active":
        if name == "SSH":
            l2, a2, _ = _unit_state(c, "ssh.socket")
            if a2 == "active":
                audit(panel_user, ip, "fs_reload", target=who(c), path=p, unit=unit, ok=True, note="socket")
                return {"ok": True, "unit": unit, "state": "socket", "log": "",
                        "message": "SSH starts for each new connection here (ssh.socket), so new connections already use the new settings."}
        raise HTTPException(409, f"{unit} is not running ({active}), so it was not reloaded. Start it on the Services page.")
    t0 = time.time()
    code, out, err = run(c, ["systemctl", "reload", "--", unit], timeout=90)
    state = active
    for _ in range(WATCH_SECONDS):                   # does it stay up?
        time.sleep(1)
        _, state, sub = _unit_state(c, unit)
        if state not in ("active", "reloading"):
            break
    log = _log_tail(c, unit, t0)
    up = state in ("active", "reloading")
    audit(panel_user, ip, "fs_reload", target=who(c), path=p, unit=unit, ok=(code == 0 and up))
    if code == 0 and up:
        return {"ok": True, "unit": unit, "state": state, "log": log, "message": f"{name} reloaded and is running with the new settings."}
    if up:
        msg = f"The reload of {unit} failed, but {name} is still running, with its old settings."
    else:
        msg = f"{unit} is not running after the reload ({state}). Look at its log below, fix the file, then start it on the Services page."
    return {"ok": False, "unit": unit, "state": state, "log": log or (err.strip()[-2000:]), "message": msg}


# ---------------- 7.9.117: old rotated logs ----------------
# Copies logrotate has already set aside in /var/log: compressed (.gz, .xz, .bz2, .zst) and numbered (syslog.1, auth.log.2.gz)
# ones, and .old. The logs being written are never touched. Measured as the account (or root, with sudo); removing them
# needs sudo. The other ways to free space (package cache, journal, old kernels, Docker ...) have their own pages and tools,
# and the Space dialog uses those.
ROTATED_EXPR = ["(", "-name", "*.gz", "-o", "-name", "*.xz", "-o", "-name", "*.bz2", "-o", "-name", "*.zst", "-o",
                "-regex", r".*\.[0-9]+", "-o", "-name", "*.old", ")"]


def _rotated(c):
    script = '{ "$@" 2>&1 1>&3 3>&- | grep -c . >&2; } 3>&1 | head -c 200000; exit 0'
    argv = ["timeout", "60", "find", "-P", "/var/log", "-xdev", "-type", "f"] + ROTATED_EXPR + ["-printf", "%s\\n"]
    code, out, err = run(c, ["/bin/sh", "-c", script, "sh"] + argv, timeout=90, limit=210000)
    sizes = [int(x) for x in out.split() if x.isdigit()]
    denied = int(err.strip().splitlines()[-1]) if err.strip() and err.strip().splitlines()[-1].isdigit() else 0
    return len(sizes), sum(sizes), denied


@router.get("/rotated")
def rotated(c: Conn = Depends(conn_dep), panel_user: str = Depends(current_user)):
    """{count, bytes, denied, sudo}: the old rotated logs in /var/log."""
    n, size, denied = _rotated(c)
    return {"count": n, "bytes": size, "denied": denied, "sudo": sudo_on(c)}


@router.post("/rotated/clean")
def rotated_clean(request: Request, c: Conn = Depends(conn_dep), panel_user: str = Depends(current_user)):
    """Removes them (with sudo): {removed, freed}."""
    if not sudo_on(c):
        raise HTTPException(403, "Old logs in /var/log are root's: turn on sudo first.")
    n, size, _ = _rotated(c)
    code, _, err = run(c, ["find", "-P", "/var/log", "-xdev", "-type", "f"] + ROTATED_EXPR + ["-delete"], timeout=300)
    n2, size2, _ = _rotated(c)
    audit(panel_user, request.client.host, "fs_rotated_clean", target=who(c), removed=n - n2, freed=size - size2, ok=(code == 0))
    if code != 0 and n2 == n:
        raise HTTPException(400, _why(err) or "The old logs could not be removed")
    return {"removed": n - n2, "freed": max(0, size - size2), "left": n2}


# ---------------- 7.9.119: compress and extract ----------------
# archiver.py, sent to the server's own python3 and run as the connected account (or root, with sudo): see that file for
# what it refuses. Extracting always makes a new folder, so it never writes over anything.
ARCHIVER = (Path(__file__).resolve().parent / "archiver.py").read_text()
ARC_NAME_RE = re.compile(r"^[^/\0]{1,200}$")


def _archiver(c, args, timeout):
    code, out, err = run(c, ["python3", "-I", "-c", ARCHIVER] + args, timeout=timeout, limit=200000)
    line = out.strip().splitlines()[-1] if out.strip() else ""
    try:
        d = json.loads(line) if line else None
    except ValueError:
        d = None
    if isinstance(d, dict) and "error" in d:
        raise HTTPException(400, str(d["error"])[:400])
    if code != 0 or not isinstance(d, dict):
        raise HTTPException(400, _why(err) or "That did not work")
    return d


def _plain_name(n, what):
    n = (n or "").strip()
    if not ARC_NAME_RE.match(n) or n in (".", ".."):
        raise HTTPException(400, f"Not a {what} name")
    return n


def _stem(name):
    for ext in (".tar.gz", ".tar.xz", ".tar.bz2", ".tar.zst", ".tgz", ".tbz2", ".txz", ".tar", ".zip"):
        if name.lower().endswith(ext) and len(name) > len(ext):
            return name[: -len(ext)]
    return name + " files"


@router.get("/archive")
def archive_info(path: str, c: Conn = Depends(conn_dep), panel_user: str = Depends(current_user)):
    """What is in an archive, before extracting it: {format, files, dirs, links, size, entries, top, unsafe, suggest}."""
    p = clean(path)
    d = _archiver(c, ["list", p], 300)
    d["suggest"] = _stem(posixpath.basename(p))
    d["folder"] = posixpath.dirname(p) or "/"
    return d


class ExtractBody(BaseModel):
    path: str
    folder: str = Field(max_length=200)                  # a new folder next to the archive


@router.post("/extract")
def extract(body: ExtractBody, request: Request, c: Conn = Depends(conn_dep), panel_user: str = Depends(current_user)):
    p = clean(body.path)
    dest = posixpath.join(posixpath.dirname(p) or "/", _plain_name(body.folder, "folder"))
    try:
        d = _archiver(c, ["extract", p, dest], 900)
    except HTTPException as e:
        audit(panel_user, request.client.host, "fs_extract", target=who(c), path=p, dest=dest, ok=False, why=str(e.detail)[:120])
        raise
    audit(panel_user, request.client.host, "fs_extract", target=who(c), path=p, dest=dest, files=d.get("files"), ok=True)
    return d


class CompressBody(BaseModel):
    path: str                                            # the folder the items are in
    names: List[str] = Field(min_length=1, max_length=1000)
    name: str = Field(max_length=200)                    # the archive's file name, in the same folder
    format: str = Field(pattern=r"^(zip|tar\.gz)$")


@router.post("/compress")
def compress(body: CompressBody, request: Request, c: Conn = Depends(conn_dep), panel_user: str = Depends(current_user)):
    folder = clean(body.path)
    names = [_plain_name(n, "file") for n in body.names]
    name = _plain_name(body.name, "file")
    ext = ".zip" if body.format == "zip" else ".tar.gz"
    if not name.lower().endswith(ext):
        name += ext
    if name in names:
        raise HTTPException(400, "The archive can't have the name of one of the items")
    outp = posixpath.join(folder, name)
    try:
        d = _archiver(c, ["compress", folder, outp, body.format] + names, 900)
    except HTTPException as e:
        audit(panel_user, request.client.host, "fs_compress", target=who(c), path=outp, ok=False, why=str(e.detail)[:120])
        raise
    audit(panel_user, request.client.host, "fs_compress", target=who(c), path=outp, items=len(names), files=d.get("files"), ok=True)
    return d


# ---------------- uploading ----------------

@router.put("/upload")
async def upload(request: Request, path: str, overwrite: bool = False,
                 c: Conn = Depends(conn_dep), panel_user: str = Depends(current_user)):
    p = clean(path)
    if p == "/":
        raise HTTPException(400, "Invalid name")
    check_name(posixpath.basename(p))
    cl = request.headers.get("content-length", "")
    if cl.isdigit() and int(cl) > MAX_UPLOAD:
        raise HTTPException(413, "File is too large (limit 500 MB)")
    tmp = posixpath.join(posixpath.dirname(p), f".upload-{secrets.token_hex(4)}.tmp")
    s = f = None
    total, done = 0, False
    try:
        s = await asyncio.to_thread(new_sftp, c)
        try:
            st = await asyncio.to_thread(s.lstat, p)
            if not overwrite:
                raise HTTPException(409, "A file with that name already exists")
            if not stat.S_ISREG(st.st_mode or 0):
                raise HTTPException(400, "Can't replace that")
        except FileNotFoundError:
            pass
        f = await asyncio.to_thread(s.open, tmp, "wb")
        f.set_pipelined(True)
        async for chunk in request.stream():
            total += len(chunk)
            if total > MAX_UPLOAD:
                raise HTTPException(413, "File is too large (limit 500 MB)")
            await asyncio.to_thread(f.write, chunk)
        await asyncio.to_thread(f.close)
        f = None
        await asyncio.to_thread(s.posix_rename, tmp, p)
        done = True
    except Exception as e:
        fail(e)
    finally:
        if f is not None:
            try:
                await asyncio.to_thread(f.close)
            except Exception:
                pass
        if s is not None:
            if not done:
                try:
                    await asyncio.to_thread(s.remove, tmp)
                except Exception:
                    pass
            try:
                await asyncio.to_thread(s.close)
            except Exception:
                pass
    audit(panel_user, request.client.host, "fs_upload", target=who(c), path=p, bytes=total)
    return {"ok": True, "bytes": total}


# ---------------- creating, renaming, moving, copying, deleting ----------------

class PathBody(BaseModel):
    path: str


class RenameBody(PathBody):
    new_name: str


class PathsBody(BaseModel):
    paths: list[str] = Field(min_length=1, max_length=200)


class MoveBody(PathsBody):
    dest: str
    auto_rename: bool = False


class ChmodBody(PathBody):
    mode: str = Field(pattern=r"^[0-7]{3,4}$")
    recursive: bool = False                          # 7.9.111: a folder and everything in it: folders get mode,
    file_mode: str = Field(default="", pattern=r"^([0-7]{3,4})?$")   # files get file_mode


# 7.9.111: changing a file's owner and group (chown), on its own or for a folder and everything in it, with a preview.
NAME_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_.-]{0,31}\$?$")
# a folder whose whole content changing owner or permissions would break the server
SYSTEM_DIRS = {"/", "/bin", "/boot", "/dev", "/etc", "/home", "/lib", "/lib32", "/lib64", "/libx32", "/media", "/mnt", "/opt", "/proc",
               "/root", "/run", "/sbin", "/snap", "/srv", "/sys", "/tmp", "/usr", "/var", "/usr/bin", "/usr/lib", "/usr/local",  # nosec B108: a list of folders to refuse, not a temp file
               "/usr/sbin", "/usr/share", "/var/lib", "/var/log"}
PREVIEW_MOST = 200000


class ChownBody(PathBody):
    owner: str = Field(default="", max_length=33)
    group: str = Field(default="", max_length=33)
    recursive: bool = False


def _account(name, kind):
    """A user or group name of this server, or "" for unchanged."""
    if not name:
        return ""
    if not NAME_RE.match(name):
        raise HTTPException(400, f"Not a {kind} name: {name}")
    try:
        (pwd.getpwnam if kind == "user" else grp.getgrnam)(name)
    except KeyError:
        raise HTTPException(400, f"There is no {kind} called {name} on this server")
    return name


def _not_system(p, what):
    if p in SYSTEM_DIRS:
        raise HTTPException(400, f"Changing the {what} of everything in {p} would break this server, so it is not done here. "
                                 "Choose a folder inside it.")


@router.post("/mkdir")
def mkdir(body: PathBody, request: Request,
          c: Conn = Depends(conn_dep), panel_user: str = Depends(current_user)):
    p = clean(body.path)
    check_name(posixpath.basename(p))
    try:
        with sftp_for(c) as s:
            if exists(s, p):
                raise HTTPException(409, "That name already exists")
            s.mkdir(p, 0o755)
    except Exception as e:
        fail(e)
    audit(panel_user, request.client.host, "fs_mkdir", target=who(c), path=p)
    return {"ok": True}


@router.post("/newfile")
def newfile(body: PathBody, request: Request,
            c: Conn = Depends(conn_dep), panel_user: str = Depends(current_user)):
    p = clean(body.path)
    check_name(posixpath.basename(p))
    try:
        with sftp_for(c) as s:
            if exists(s, p):
                raise HTTPException(409, "That name already exists")
            with s.open(p, "wx"):
                pass
    except Exception as e:
        fail(e)
    audit(panel_user, request.client.host, "fs_newfile", target=who(c), path=p)
    return {"ok": True}


@router.post("/rename")
def rename(body: RenameBody, request: Request,
           c: Conn = Depends(conn_dep), panel_user: str = Depends(current_user)):
    p = clean(body.path)
    if p == "/":
        raise HTTPException(400, "Can't rename the top folder")
    dst = posixpath.join(posixpath.dirname(p), check_name(body.new_name))
    try:
        with sftp_for(c) as s:
            if exists(s, dst):
                raise HTTPException(409, "That name already exists")
            s.rename(p, dst)
    except Exception as e:
        fail(e)
    audit(panel_user, request.client.host, "fs_rename", target=who(c), path=p, to=dst)
    return {"ok": True}


def free_copy_name(s, dest, name):
    stem, ext = posixpath.splitext(name)
    for i in range(1, 100):
        label = " (copy)" if i == 1 else f" (copy {i})"
        cand = posixpath.join(dest, f"{stem}{label}{ext}")
        if not exists(s, cand):
            return cand
    raise HTTPException(409, "Too many copies of this name")


def transfer(op, body, request, c, panel_user):
    dest = clean(body.dest)
    plan = []
    try:
        with sftp_for(c) as s:
            if not stat.S_ISDIR(s.stat(dest).st_mode or 0):
                raise HTTPException(400, "The destination is not a folder")
            for raw in body.paths:
                src = clean(raw)
                name = posixpath.basename(src)
                if src == "/" or not name:
                    raise HTTPException(400, "Invalid source")
                if dest == src or dest.startswith(src.rstrip("/") + "/"):
                    raise HTTPException(400, "Can't put a folder inside itself")
                if op == "move" and posixpath.dirname(src) == dest:
                    continue
                target = posixpath.join(dest, name)
                if exists(s, target):
                    if op == "move" or not body.auto_rename:
                        raise HTTPException(409, f'"{name}" already exists in the destination')
                    target = free_copy_name(s, dest, name)
                plan.append((src, target))
    except Exception as e:
        fail(e)
    for src, target in plan:
        argv = ["cp", "-a", "--", src, target] if op == "copy" else ["mv", "--", src, target]
        code, _, err = run(c, argv)
        if code != 0:
            audit(panel_user, request.client.host, "fs_" + op, target=who(c), path=src, to=target, ok=False)
            raise HTTPException(400, err.strip()[:300] or f"The {op} failed")
    audit(panel_user, request.client.host, "fs_" + op, target=who(c), paths=body.paths[:20], to=dest, ok=True)
    return {"ok": True}


@router.post("/copy")
def copy(body: MoveBody, request: Request,
         c: Conn = Depends(conn_dep), panel_user: str = Depends(current_user)):
    return transfer("copy", body, request, c, panel_user)


@router.post("/move")
def move(body: MoveBody, request: Request,
         c: Conn = Depends(conn_dep), panel_user: str = Depends(current_user)):
    return transfer("move", body, request, c, panel_user)


def deletable(c, given):
    """The paths, cleaned, when all of them may be deleted or put in the recycle bin."""
    paths = [clean(x) for x in given]
    home = posixpath.normpath(c.home)
    for p in paths:
        if p == "/" or p == home:
            raise HTTPException(400, f"Refusing to delete {p}")
    needed = _needed_dirs(c, paths)                  # 7.9.115: never a folder the server needs, even with sudo
    if needed:
        raise HTTPException(400, f"{needed[0]} is a folder this server needs, so it is not deleted here. Delete what is inside it instead.")
    return paths


@router.post("/delete")
def delete(body: PathsBody, request: Request,
           c: Conn = Depends(conn_dep), panel_user: str = Depends(current_user)):
    paths = deletable(c, body.paths)
    code, _, err = run(c, ["rm", "-rf", "--", *paths])
    audit(panel_user, request.client.host, "fs_delete", target=who(c), paths=paths[:20], ok=(code == 0))
    if code != 0:
        raise HTTPException(400, err.strip()[:300] or "The delete failed")
    return {"ok": True}


@router.post("/chmod")
def chmod(body: ChmodBody, request: Request,
          c: Conn = Depends(conn_dep), panel_user: str = Depends(current_user)):
    p = clean(body.path)
    if not body.recursive:
        try:
            with sftp_for(c) as s:
                s.chmod(p, int(body.mode, 8))
        except Exception as e:
            fail(e)
        audit(panel_user, request.client.host, "fs_chmod", target=who(c), path=p, mode=body.mode)
        return {"ok": True}
    # 7.9.111: a folder and everything in it. Links are left alone (find -P, never followed); folders get mode, files file_mode.
    if not body.file_mode:
        raise HTTPException(400, "Say what the files inside get (for example 644)")
    _not_system(p, "permissions")
    code, _, err = run(c, ["find", "-P", p, "(", "-type", "d", "-exec", "chmod", body.mode, "{}", "+", ")", "-o",
                           "(", "-type", "f", "-exec", "chmod", body.file_mode, "{}", "+", ")"], timeout=900)
    audit(panel_user, request.client.host, "fs_chmod", target=who(c), path=p, mode=body.mode, file_mode=body.file_mode, recursive=True, ok=(code == 0))
    if code != 0:
        raise HTTPException(400, _why(err) or "Some permissions could not be changed")
    return {"ok": True}


def _why(err):
    """The first lines of a command's errors, without repeating the same kind of line."""
    lines = [x.strip() for x in err.splitlines() if x.strip()]
    if not lines:
        return ""
    more = f" (and {len(lines) - 3} more)" if len(lines) > 3 else ""
    return "; ".join(lines[:3])[:400] + more


@router.get("/owners")
def owners(c: Conn = Depends(conn_dep), panel_user: str = Depends(current_user)):
    """7.9.111: the users and groups of this server, for Properties: people (uid 1000 and up) and root first."""
    def order(name, n):
        return (0 if n == 0 else 1 if 1000 <= n < 60000 else 2, name)
    users = sorted(((u.pw_name, u.pw_uid) for u in pwd.getpwall()), key=lambda x: order(*x))[:3000]
    groups = sorted(((g.gr_name, g.gr_gid) for g in grp.getgrall()), key=lambda x: order(*x))[:3000]
    return {"users": [{"name": n, "id": i} for n, i in users], "groups": [{"name": n, "id": i} for n, i in groups], "sudo": sudo_on(c)}


@router.get("/ownership")
def ownership(path: str, c: Conn = Depends(conn_dep), panel_user: str = Depends(current_user)):
    """7.9.111: before changing a folder and everything in it: how many folders, files and links it holds, and who owns
    them now ({owners: [{owner, group, count}]}, the most first). Counts stop at PREVIEW_MOST."""
    p = clean(path)
    script = ('find -P "$1" -printf "%y %u:%g\\n" 2>/dev/null | head -n ' + str(PREVIEW_MOST + 1) +
              " | awk '{t[$1]++; o[$2]++; n++} END {for (x in t) print \"T\", x, t[x]; for (x in o) print \"O\", x, o[x]; print \"N\", n+0}'")
    code, out, err = run(c, ["/bin/sh", "-c", script, "sh", p], timeout=120)
    kinds, by, n = {}, {}, 0
    for ln in out.splitlines():
        f = ln.split(" ")
        if len(f) == 3 and f[0] in ("T", "O") and f[2].isdigit():
            (kinds if f[0] == "T" else by)[f[1]] = int(f[2])
        elif len(f) == 2 and f[0] == "N" and f[1].isdigit():
            n = int(f[1])
    if not n:
        raise HTTPException(400, _why(err) or "That folder could not be read")
    more = n > PREVIEW_MOST
    folders, files, links = kinds.get("d", 0), kinds.get("f", 0), kinds.get("l", 0)
    other = sum(kinds.values()) - folders - files - links
    top = sorted(by.items(), key=lambda x: -x[1])
    return {"path": p, "folders": folders, "files": files, "links": links, "other": other, "more": more,
            "owners": [{"owner": k.partition(":")[0], "group": k.partition(":")[2], "count": n} for k, n in top[:8]],
            "owners_more": max(0, len(top) - 8), "system": p in SYSTEM_DIRS}


@router.post("/chown")
def chown(body: ChownBody, request: Request, c: Conn = Depends(conn_dep), panel_user: str = Depends(current_user)):
    """7.9.111: a new owner, group, or both. Giving a file to another account needs sudo; changing the group to one of the
    account's own groups does not. A link itself is changed, never what it points to (-h, and -P for a folder)."""
    p = clean(body.path)
    owner, group = _account(body.owner, "user"), _account(body.group, "group")
    if not owner and not group:
        raise HTTPException(400, "Choose a new owner, a new group, or both")
    if body.recursive:
        _not_system(p, "owner")
    if p == "/":
        raise HTTPException(400, "The owner of / is not changed here")
    spec = owner + (":" + group if group else "")
    argv = (["chown", "-h"] + (["-R", "-P"] if body.recursive else []) + ["--", spec, p]) if owner else \
           (["chgrp", "-h"] + (["-R", "-P"] if body.recursive else []) + ["--", group, p])
    code, _, err = run(c, argv, timeout=900 if body.recursive else 60)
    audit(panel_user, request.client.host, "fs_chown", target=who(c), path=p, owner=owner, group=group, recursive=body.recursive, ok=(code == 0))
    if code != 0:
        why = _why(err) or "The owner could not be changed"
        if "not permitted" in why.lower() and not sudo_on(c):
            why += ". Giving files to another account needs sudo: turn it on first."
        raise HTTPException(403 if "not permitted" in why.lower() else 400, why)
    return {"ok": True}
