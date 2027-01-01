"""7.9.132: a file shared by link: anyone who has the link can download it, without a panel account.

- Sharing copies the file into the panel's own data (sharelinks/, readable by the panel only). The link hands out that copy:
  nobody who has it reaches the file system, the Linux account or the panel, and later changes to the file are not shared.
- The link is /share.html#TOKEN. What follows # never leaves the browser in an address, so it is in no web log, no Referer,
  and a chat app that looks a link up for a preview finds nothing and uses nothing up. The panel keeps only the token's
  SHA-256, so a link is shown once; a new one can be made for the same file, and the old one stops.
- It ends at its time (at most 30 days), at its number of downloads, when it is cancelled, or when the person who made it is
  no longer an administrator; the copy is deleted then. All of these answer the same, so a guess learns nothing.
- With a password, ten wrong ones in a row stop the link for 15 minutes.
- The download itself is an address that works once, for a minute.
- 7.9.133: a message by the alert channels that are on (email and chat): when the file is downloaded, for a link that asks
  for it, the first at once and then at most one every ten minutes, with all of them in it; and, for every link, when wrong
  passwords have paused it, at most one every six hours. Sending never delays or stops a download.
Making, seeing and cancelling links is for administrators (/api/fs/links). The panel's list of allowed addresses, where it
is on, holds for shared links too."""
import hashlib, os, re, secrets, shutil, socket, threading, time
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field
from argon2 import PasswordHasher
from argon2.exceptions import Argon2Error, InvalidHashError
from urllib.parse import quote
import auth, fs, roles, signin_hooks as hooks, signinnotice, store
from auth import current_user
from audit import audit
from fs import Conn, conn_dep
from paths import DATA

router = APIRouter(prefix="/api/fs/links")
public = APIRouter(prefix="/api/share")
DIR = DATA / "sharelinks"
MOST_SIZE = 500 * 1024 * 1024
MOST_LINKS = 50
LEAVE_FREE = 1024 ** 3                               # disk space that stays free
MOST_HOURS = 30 * 24
TRIES, PAUSE = 10, 15 * 60
TICKET = 60
TELL_EVERY, GUESS_EVERY = 10 * 60, 6 * 3600          # seconds between messages about one link
GONE = "This link does not work. It may have ended or been cancelled. Ask the person who sent it for a new one."
ph = PasswordHasher()
_lock = threading.RLock()
_wrong = {}                                          # link id -> [wrong passwords in a row, paused until]
_news, _guessed = {}, {}                             # link id -> downloads to tell about; -> when guessing was last told
_nlock = threading.Lock()
_tickets = {}                                        # one-time download address -> (link id, until)

with store._lock:
    store._conn.execute("CREATE TABLE IF NOT EXISTS share_links (id TEXT PRIMARY KEY, token TEXT NOT NULL UNIQUE, name TEXT NOT NULL, path TEXT NOT NULL, "
                        "account TEXT NOT NULL, size INTEGER NOT NULL, made INTEGER NOT NULL, maker TEXT NOT NULL, expires INTEGER NOT NULL, "
                        "password TEXT NOT NULL, most INTEGER NOT NULL, used INTEGER NOT NULL, last INTEGER NOT NULL)")
    if "tell" not in [x[1] for x in store._conn.execute("PRAGMA table_info(share_links)")]:      # 7.9.133
        store._conn.execute("ALTER TABLE share_links ADD COLUMN tell INTEGER NOT NULL DEFAULT 0")
    store._conn.commit()
COLS = ("id", "token", "name", "path", "account", "size", "made", "maker", "expires", "password", "most", "used", "last", "tell")


def sql(q, a=()):
    with store._lock:
        cur = store._conn.execute(q, a)
        rows = cur.fetchall()
        store._conn.commit()
        return [dict(zip(COLS, r)) for r in rows] if q.startswith("SELECT") else cur.rowcount


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def copy_of(i):
    return DIR / i


def end(i):
    """Forget a link and delete its copy (a download going on finishes)."""
    n = sql("DELETE FROM share_links WHERE id=?", (i,))
    copy_of(i).unlink(missing_ok=True)
    _wrong.pop(i, None)
    return n


def live(r):
    return r["expires"] > time.time() and not (r["most"] and r["used"] >= r["most"]) and \
        roles.role_of(auth.load_users().get(r["maker"])) == "admin" and copy_of(r["id"]).is_file()


def sweep():
    """Links that have ended, and copies without a link."""
    with _lock:
        rows = sql("SELECT * FROM share_links")
        keep = set()
        for r in rows:
            if live(r):
                keep.add(r["id"])
            else:
                end(r["id"])
        try:
            for f in DIR.iterdir():
                if f.name not in keep and time.time() - f.stat().st_mtime > 3600:      # an hour: one may be being made
                    f.unlink(missing_ok=True)
        except FileNotFoundError:
            pass


def loop():
    while True:
        try:
            sweep()
        except Exception:
            pass                                     # tried again in ten minutes
        time.sleep(600)


def start():
    threading.Thread(target=loop, daemon=True, name="sharelinks").start()


# ---------------- messages (7.9.133) ----------------
def send(subject, text):
    hooks.send_all(f"[{socket.gethostname()}] {subject}", text + "\nTo cancel it or make a new link: File manager, Share.\n", failed="share_link_message_failed")


def downloaded(r, ip, last):
    """One more download of r (its row, already counted)."""
    with _nlock:
        now = time.time()
        for k in [k for k, v in _news.items() if not v["got"] and v["after"] < now]:
            _news.pop(k)
        n = _news.setdefault(r["id"], {"got": [], "after": 0, "count": 0})
        n["count"] += 1
        n["r"], n["last"] = r, last
        n["got"] = (n["got"] + [f"{hooks.clock()} from {hooks.clean(ip, 64)}"])[-20:]
        if n["count"] > 1:
            return                                   # a message is on its way already
        t = threading.Timer(max(0, n["after"] - now), tell_downloads, [r["id"]])
    t.daemon = True
    t.start()


def tell_downloads(i):
    with _nlock:
        n = _news[i]
        r, got, count, last = n["r"], n["got"], n["count"], n["last"]
        n.update(got=[], count=0, after=time.time() + TELL_EVERY)
    name = hooks.clean(r["name"], 120)
    lines = [f"{name} was downloaded {'once' if count == 1 else f'{count} times'} with its shared link:"]
    lines += ["  " + g for g in got] + ([f"  and {count - len(got)} before these"] if count > len(got) else [])
    lines += ["", f"File: {hooks.clean(r['path'], 400)}", f"Shared by: {hooks.clean(r['maker'], 64)}",
              f"Downloads so far: {r['used']}" + (f" of {r['most']}" if r["most"] else "")]
    if last:
        lines.append("That was the last one it allowed, so the link has ended.")
    send(f"{name} was downloaded" + (f" ({count} times)" if count > 1 else ""), "\n".join(lines))


def guessing(r, ip):
    """Wrong passwords have just paused r's link."""
    now = time.time()
    with _nlock:
        for k in [k for k, v in _guessed.items() if now - v > GUESS_EVERY]:
            _guessed.pop(k)
        if r["id"] in _guessed:
            return
        _guessed[r["id"]] = now
    name = hooks.clean(r["name"], 120)
    text = (f"Someone typed {TRIES} wrong passwords in a row for the shared link to {name}, the last one at {hooks.clock()} from {hooks.clean(ip, 64)}.\n"
            f"The link is paused for {PAUSE // 60} minutes each time this happens. Nothing was downloaded with those tries.\n\n"
            f"File: {hooks.clean(r['path'], 400)}\nShared by: {hooks.clean(r['maker'], 64)}\n\n"
            "If it was not the person you sent it to, the link has reached someone else: cancel it, or make a new one.")
    threading.Thread(target=send, args=(f"Wrong passwords for the shared file {name}", text), daemon=True, name="sharelink-message").start()


# ---------------- for administrators ----------------
def shown(r):
    return {**{k: r[k] for k in ("id", "name", "path", "account", "size", "made", "maker", "expires", "most", "used", "last")}, "password": bool(r["password"]), "tell": bool(r["tell"])}


@router.get("")
def links(user: str = Depends(current_user)):
    sweep()
    return {"links": [shown(r) for r in sql("SELECT * FROM share_links ORDER BY made DESC")], "channels": signinnotice.channels()}


class ShareBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    path: str = Field(min_length=1, max_length=4096)
    hours: int = Field(default=24, ge=1, le=MOST_HOURS)
    most: int = Field(default=0, ge=0, le=1000)      # downloads; 0: no limit
    password: str = Field(default="", max_length=200)
    tell: bool = False                               # 7.9.133: a message when it is downloaded


@router.post("")
def share(body: ShareBody, request: Request, c: Conn = Depends(conn_dep), panel_user: str = Depends(current_user)):
    """{id, token, ...}: the token is not kept and not shown again."""
    if body.password and len(body.password) < 6:
        raise HTTPException(400, "Use at least 6 characters for the password")
    sweep()
    if len(sql("SELECT * FROM share_links")) >= MOST_LINKS:
        raise HTTPException(409, f"There are {MOST_LINKS} shared links already. Cancel some first.")
    p = fs.clean(body.path)
    s, f, size = fs._open_file(c, p)
    i, token = secrets.token_hex(16), secrets.token_urlsafe(32)
    done = False
    try:
        if size > MOST_SIZE:
            raise HTTPException(413, "Files up to 500 MB can be shared by link")
        DIR.mkdir(mode=0o700, exist_ok=True)
        if shutil.disk_usage(DIR).free - size < LEAVE_FREE:
            raise HTTPException(507, "There is not enough free disk space for a copy of this file (1 GB has to stay free)")
        got = 0
        with os.fdopen(os.open(copy_of(i), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as out:
            while chunk := f.read(262144):
                got += len(chunk)
                if got > MOST_SIZE:
                    raise HTTPException(413, "Files up to 500 MB can be shared by link")
                out.write(chunk)
        now = int(time.time())
        r = dict(zip(COLS, (i, digest(token), p.rsplit("/", 1)[-1], p, c.user, got, now, panel_user, now + body.hours * 3600,
                            ph.hash(body.password) if body.password else "", body.most, 0, 0, int(body.tell))))
        sql(f"INSERT INTO share_links ({', '.join(COLS)}) VALUES ({', '.join('?' * len(COLS))})", tuple(r[k] for k in COLS))      # nosec B608: fixed names
        done = True
    except HTTPException:
        raise
    except Exception as e:
        fs.fail(e)
    finally:
        for x in (f, s):
            try:
                x.close()
            except Exception:
                pass
        if not done:
            copy_of(i).unlink(missing_ok=True)
    audit(panel_user, request.client.host, "share_link", target=fs.who(c), path=p, bytes=got, link=i[:8], hours=body.hours, most=body.most, password=bool(body.password), tell=body.tell)
    return {**shown(r), "token": token}


def one(i):
    r = sql("SELECT * FROM share_links WHERE id=?", (i,)) if re.fullmatch(r"[0-9a-f]{32}", i) else []
    if not r or not live(r[0]):
        raise HTTPException(404, "That link has ended already")
    return r[0]


@router.post("/{i}/renew")
def renew(i: str, request: Request, panel_user: str = Depends(current_user)):
    """A new link for the same file and settings; the old one stops. {token, ...}"""
    with _lock:
        r = one(i)
        token = secrets.token_urlsafe(32)
        sql("UPDATE share_links SET token=? WHERE id=?", (digest(token), i))
        for k in [k for k, v in _tickets.items() if v[0] == i]:
            _tickets.pop(k, None)
    audit(panel_user, request.client.host, "share_link_new", path=r["path"], link=i[:8])
    return {**shown(r), "token": token}


class TellBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    tell: bool


@router.put("/{i}")
def set_tell(i: str, body: TellBody, request: Request, panel_user: str = Depends(current_user)):
    """7.9.133: whether a message is sent when it is downloaded."""
    r = one(i)
    sql("UPDATE share_links SET tell=? WHERE id=?", (int(body.tell), i))
    audit(panel_user, request.client.host, "share_link_tell", path=r["path"], link=i[:8], tell=body.tell)
    return shown({**r, "tell": int(body.tell)})


@router.delete("/{i}")
def cancel(i: str, request: Request, panel_user: str = Depends(current_user)):
    with _lock:
        r = one(i)
        end(i)
    audit(panel_user, request.client.host, "share_link_cancel", path=r["path"], link=i[:8], used=r["used"])
    return {"ok": True}


# ---------------- for whoever has the link ----------------
class Token(BaseModel):
    model_config = ConfigDict(extra="forbid")
    token: str = Field(max_length=100)
    password: str = Field(default="", max_length=200)


def find(token):
    r = sql("SELECT * FROM share_links WHERE token=?", (digest(token),))
    if not r or not live(r[0]):
        raise HTTPException(404, GONE)
    return r[0]


@public.post("/open")
def open_link(body: Token):
    """What the link is for: {name, size, expires, left, password}; left: downloads, or null for no limit."""
    r = find(body.token)
    return {"name": r["name"], "size": r["size"], "expires": r["expires"], "left": r["most"] - r["used"] if r["most"] else None, "password": bool(r["password"])}


@public.post("/start")
def start_download(body: Token, request: Request):
    """{url}: the download's own address, for one use within a minute."""
    r = find(body.token)
    if r["password"]:
        with _lock:                                  # one at a time, so many at once get no more than TRIES
            n, until = _wrong.get(r["id"], [0, 0])
            if until > time.time():
                raise HTTPException(429, f"Too many wrong passwords. Try again in {int((until - time.time()) / 60) + 1} minutes.")
            try:
                ph.verify(r["password"], body.password)
                _wrong.pop(r["id"], None)
            except (Argon2Error, InvalidHashError):
                n += 1
                _wrong[r["id"]] = [0, time.time() + PAUSE] if n >= TRIES else [n, 0]
                audit("", request.client.host, "share_link_wrong_password", link=r["id"][:8], path=r["path"], paused=n >= TRIES)
                if n >= TRIES:
                    guessing(r, request.client.host)
                raise HTTPException(403, "That is not the password")
    now = time.time()
    with _lock:
        for k in [k for k, v in _tickets.items() if v[1] < now]:
            _tickets.pop(k, None)
        if sum(v[0] == r["id"] for v in _tickets.values()) >= 20:      # for each link, so one can't get in the way of another
            raise HTTPException(429, "Too many downloads are starting. Try again in a minute.")
        t = secrets.token_urlsafe(32)
        _tickets[t] = (r["id"], now + TICKET)
    return {"url": f"/api/share/get/{t}/{quote(r['name'], safe='')}"}


@public.get("/get/{ticket}/{name}")
def get(ticket: str, name: str, request: Request):
    with _lock:
        i, until = _tickets.pop(ticket, ("", 0))
        rows = sql("SELECT * FROM share_links WHERE id=?", (i,)) if until > time.time() else []
        if not rows or not live(rows[0]):
            raise HTTPException(404, "This download address works once. Go back to the link and press Download again.")
        r = rows[0]
        f = open(copy_of(i), "rb")
        sql("UPDATE share_links SET used=used+1, last=? WHERE id=?", (int(time.time()), i))
        last = bool(r["most"]) and r["used"] + 1 >= r["most"]
        if last:
            end(i)                                   # the open file is still read to its end
    audit("", request.client.host, "share_link_download", link=i[:8], path=r["path"], by=r["maker"], number=r["used"] + 1, **({"last": True} if last else {}))
    if r["tell"]:
        downloaded({**r, "used": r["used"] + 1}, request.client.host, last)

    def gen():
        with f:
            while chunk := f.read(262144):
                yield chunk
    return StreamingResponse(gen(), media_type="application/octet-stream", headers={
        "Content-Disposition": fs.disposition(r["name"]), "Content-Length": str(r["size"]), "X-Content-Type-Options": "nosniff", "Cache-Control": "no-store"})
