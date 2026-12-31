"""The File manager on the phone (7.9.129): /api/mobile/v1/files (contract section 60), and its web switch /api/fs/phones.

A phone never reached /api/fs before, and still does not: these are its own, fewer calls, on top of the same functions, so
every check, copy and audit line is the web's. They need capability `files`: an administrator, on a full phone, and only
when it is switched on in the web panel's File manager (off by default; unreadable means off).

  * As on the web, the phone connects as a Linux account with that account's own password, over SSH on this machine, and
    sees and changes only what that account may. sudo is a second step with the password again, for 30 minutes at most.
  * A connection belongs to one paired phone. Unpairing it, a read-only pairing, the person losing the administrator role,
    switching this off, or 15 minutes without use ends it.
  * Passwords are never put in the idempotency table, a log or an answer.
  * The phone gets: look, view and edit text files (with the web's checks and kept versions), the end of a large file, new
    file or folder, rename, versions, and the recycle bin. Deleting for good, moving, permissions and owners stay on the web.
Every audited line carries the phone."""
import contextlib, posixpath, stat
from typing import List
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field
import auth, fs, recyclebin, roles, store
from audit import audit, phone_tag
from auth import current_user
from mobileapi import router, reply, require, idempotent

web = APIRouter(prefix="/api/fs/phones")
PHONE_LIST = 1000                                    # rows of one folder; more: the phone filters by name on the server
TAIL = 200 * 1024                                    # of a file too large for the editor

with store._lock:
    store._conn.execute("CREATE TABLE IF NOT EXISTS phone_files (id INTEGER PRIMARY KEY CHECK (id = 1), enabled INTEGER NOT NULL)")
    store._conn.commit()


def enabled():
    try:
        with store._lock:
            r = store._conn.execute("SELECT enabled FROM phone_files WHERE id=1").fetchall()
            store._conn.commit()
        return bool(r and r[0][0])
    except Exception:
        return False


def may_stay(pid):
    """Whether a phone's connections may stay open: paired, not read-only, an administrator's, and switched on."""
    import mobile
    if not enabled():
        return False
    p = mobile.load()["phones"].get(pid)
    return bool(p) and not p.get("ro") and roles.role_of(auth.load_users().get(p["user"])) == "admin"


class Switch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    enabled: bool


@web.get("")
def get_switch(user: str = Depends(current_user)):
    return {"enabled": enabled()}


@web.put("")
def set_switch(body: Switch, request: Request, user: str = Depends(current_user)):
    with store._lock:
        store._conn.execute("INSERT OR REPLACE INTO phone_files (id, enabled) VALUES (1, ?)", (int(body.enabled),))
        store._conn.commit()
    if not body.enabled:
        fs.close_phones()
    audit(user, request.client.host, "phone_files_setting", enabled=bool(body.enabled))
    return {"enabled": enabled()}


@contextlib.contextmanager
def _as_phone(request, user):
    """The right to do this, and the phone in every audit line written meanwhile."""
    require(request, user, "files")
    ph = getattr(request.state, "phone", None)
    if not ph:
        raise HTTPException(403, "This is for the phone app. Use the File manager on the web.")
    t = phone_tag.set(ph["id"])
    try:
        yield
    finally:
        phone_tag.reset(t)


def _checked(detail):
    """A refused save or reload (a config check found a problem) as an answer the phone can show."""
    return {"check": detail.get("check", ""), "output": str(detail.get("output", ""))[-4000:], "message": detail.get("message", ""),
            "force": bool(detail.get("force")), "version": detail.get("version", "")}


ACCOUNT = Query(max_length=32)
PATH = Query(max_length=4096)


@router.get("/files/accounts")
def accounts(request: Request, user: str = Depends(current_user)):
    with _as_phone(request, user):
        return reply(request, {"accounts": fs.accounts(request, user)})


class Connect(BaseModel):
    model_config = ConfigDict(extra="forbid")
    account: str = Field(pattern=r"^[A-Za-z_][A-Za-z0-9_.-]{0,31}$")
    password: str = Field(min_length=1, max_length=256)


@router.post("/files/connect")
def connect(body: Connect, request: Request, user: str = Depends(current_user)):
    with _as_phone(request, user):
        d = fs.connect(fs.ConnectBody(user=body.account, password=body.password), request, user)
        return reply(request, {"account": d["user"], "home": d["home"]})


class Account(BaseModel):
    model_config = ConfigDict(extra="forbid")
    account: str = Field(max_length=32)


@router.post("/files/disconnect")
def disconnect(body: Account, request: Request, user: str = Depends(current_user)):
    with _as_phone(request, user):
        return reply(request, fs.disconnect(request, body.account, user))


class Sudo(Account):
    on: bool
    password: str = Field(default="", max_length=256)


@router.post("/files/sudo")
def sudo(body: Sudo, request: Request, user: str = Depends(current_user)):
    with _as_phone(request, user):
        c = fs.conn_dep(request, body.account, user)
        return reply(request, fs.sudo(fs.SudoBody(on=body.on, password=body.password), request, c, user))


@router.get("/files/list")
def list_dir(request: Request, account: str = ACCOUNT, path: str = PATH, q: str = Query(default="", max_length=100), user: str = Depends(current_user)):
    """Folders first, by name, at most PHONE_LIST; q: only names that contain it."""
    with _as_phone(request, user):
        c = fs.conn_dep(request, account, user)
        d = fs.list_dir(path, False, c, user)
        rows = [x for x in d["items"] if q.lower() in x["name"].lower()]
        rows.sort(key=lambda x: (not (x["type"] == "dir" or x["link_dir"]), x["name"].lower(), x["name"]))
        return reply(request, {"path": d["path"], "items": rows[:PHONE_LIST], "count": len(rows), "more": d["truncated"] or len(rows) > PHONE_LIST,
                               "free": d["free"], "sudo": fs.sudo_on(c)})


@router.get("/files/read")
def read(request: Request, account: str = ACCOUNT, path: str = PATH, user: str = Depends(current_user)):
    with _as_phone(request, user):
        c = fs.conn_dep(request, account, user)
        d = fs.read_text(path, request, c, user)
        return reply(request, {k: d[k] for k in ("text", "version", "check", "check_when")})


@router.get("/files/tail")
def tail(request: Request, account: str = ACCOUNT, path: str = PATH, user: str = Depends(current_user)):
    """The last TAIL bytes of a file of any size, to look at only: {text, size, from}."""
    with _as_phone(request, user):
        c = fs.conn_dep(request, account, user)
        p = fs.clean(path)
        try:
            with fs.sftp_for(c) as s:
                st = s.stat(p)
                if not stat.S_ISREG(st.st_mode or 0):
                    raise HTTPException(400, "Not a regular file")
                size = st.st_size or 0
                at = max(0, size - TAIL)
                with s.open(p, "rb") as f:
                    f.seek(at)
                    data = f.read(TAIL)
        except Exception as e:
            fs.fail(e)
        if b"\0" in data:
            raise HTTPException(415, "Not a text file")
        if at and b"\n" in data[:4096]:              # from the start of a line
            cut = data.index(b"\n") + 1
            data, at = data[cut:], at + cut
        audit(user, request.client.host, "fs_read", target=fs.who(c), path=p, part="end")
        return reply(request, {"text": data.decode("utf-8", "replace"), "size": size, "from": at})


class Write(Account):
    path: str = Field(max_length=4096)
    text: str = Field(max_length=fs.MAX_EDIT)
    version: str = Field(max_length=60)
    force: bool = False


@router.put("/files/write")
def write(body: Write, request: Request, user: str = Depends(current_user)):
    """{saved: true, version, checked, note, reload} or {saved: false, check, output, message, force, version}."""
    with _as_phone(request, user):
        c = fs.conn_dep(request, body.account, user)
        try:
            d = fs.write_text(fs.WriteBody(path=body.path, text=body.text, version=body.version, force=body.force), request, c, user)
        except HTTPException as e:
            if isinstance(e.detail, dict):
                return reply(request, {"saved": False, **_checked(e.detail)})
            raise
        return reply(request, {"saved": True, **{k: d[k] for k in ("version", "checked", "note", "reload")}, "kept": bool(d["backup"])})


class One(Account):
    path: str = Field(max_length=4096)


@router.post("/files/reload")
def reload(body: One, request: Request, user: str = Depends(current_user)):
    with _as_phone(request, user):
        c = fs.conn_dep(request, body.account, user)
        try:
            d = fs.reload_service(fs.ReloadBody(path=body.path), request, c, user)
        except HTTPException as e:
            if isinstance(e.detail, dict):
                return reply(request, {"ok": False, "message": e.detail.get("message", ""), "log": str(e.detail.get("output", ""))[-4000:]})
            raise
        return reply(request, {k: d[k] for k in ("ok", "message", "log")})


class New(One):
    folder: bool = False


@router.post("/files/new")
def new(body: New, request: Request, user: str = Depends(current_user)):
    with _as_phone(request, user):
        c = fs.conn_dep(request, body.account, user)

        def make():
            (fs.mkdir if body.folder else fs.newfile)(fs.PathBody(path=body.path), request, c, user)
            return 200, {"path": fs.clean(body.path)}
        return idempotent(request, user, "files_new", body.model_dump(), make)


class Rename(One):
    name: str = Field(min_length=1, max_length=255)


@router.post("/files/rename")
def rename(body: Rename, request: Request, user: str = Depends(current_user)):
    with _as_phone(request, user):
        c = fs.conn_dep(request, body.account, user)

        def make():
            fs.rename(fs.RenameBody(path=body.path, new_name=body.name), request, c, user)
            return 200, {"path": posixpath.join(posixpath.dirname(fs.clean(body.path)), body.name)}
        return idempotent(request, user, "files_rename", body.model_dump(), make)


# ---------------- versions ----------------
@router.get("/files/versions")
def versions(request: Request, account: str = ACCOUNT, path: str = PATH, user: str = Depends(current_user)):
    with _as_phone(request, user):
        d = fs.history(path, fs.conn_dep(request, account, user), user)
        return reply(request, {k: d[k] for k in ("path", "copies", "sudo", "keep")})


@router.get("/files/versions/diff")
def version_diff(request: Request, account: str = ACCOUNT, path: str = PATH, id: str = Query(max_length=20), user: str = Depends(current_user)):
    """That version against the file now, as lines for a narrow screen: {same, added, removed, more, lines: [[op, text]]}, op
    " " (both), "-" (only in that version), "+" (only now) or "@" (a gap)."""
    with _as_phone(request, user):
        d = fs.history_diff(path, id, "", fs.conn_dep(request, account, user), user)
        lines = []
        for n, h in enumerate(d["hunks"]):
            if n:
                lines.append(["@", ""])
            old, now = [], []
            for r in h + [{"op": "same", "a": None}]:
                if r["op"] == "same":
                    lines += [["-", x] for x in old] + [["+", x] for x in now]
                    old, now = [], []
                    if r["a"] is not None:
                        lines.append([" ", r["a"][:2000]])
                    continue
                if r["a"] is not None:
                    old.append(r["a"][:2000])
                if r["b"] is not None:
                    now.append(r["b"][:2000])
        return reply(request, {"same": d["same"], "added": d["added"], "removed": d["removed"], "lines": lines[:2000], "more": len(lines) > 2000})


@router.get("/files/versions/text")
def version_text(request: Request, account: str = ACCOUNT, path: str = PATH, id: str = Query(max_length=20), user: str = Depends(current_user)):
    with _as_phone(request, user):
        d = fs.history_copy(path, id, request, fs.conn_dep(request, account, user), user)
        return reply(request, {"text": d["text"]})


# ---------------- the recycle bin ----------------
class Paths(Account):
    paths: List[str] = Field(min_length=1, max_length=200)


@router.post("/files/bin/put")
def bin_put(body: Paths, request: Request, user: str = Depends(current_user)):
    with _as_phone(request, user):
        c = fs.conn_dep(request, body.account, user)

        def make():
            d = recyclebin.put(fs.PathsBody(paths=body.paths), request, c, user)
            store_ = "root" if d["sudo"] else "yours"
            return 200, {"moved": [{**x, "store": store_} for x in d["moved"]], "failed": d["failed"]}
        return idempotent(request, user, "files_bin_put", body.model_dump(), make)


@router.get("/files/bin")
def bin_list(request: Request, account: str = ACCOUNT, user: str = Depends(current_user)):
    with _as_phone(request, user):
        d = recyclebin.listing(fs.conn_dep(request, account, user), user)
        return reply(request, {"items": d["items"][:PHONE_LIST], "count": d["count"], "bytes": d["bytes"], "days": d["days"], "sudo": d["sudo"]})


class Restore(Account):
    items: List[recyclebin.Item] = Field(min_length=1, max_length=200)
    rename: bool = False


@router.post("/files/bin/restore")
def bin_restore(body: Restore, request: Request, user: str = Depends(current_user)):
    with _as_phone(request, user):
        c = fs.conn_dep(request, body.account, user)

        def make():
            return 200, recyclebin.restore(recyclebin.RestoreBody(items=body.items, rename=body.rename), request, c, user)
        return idempotent(request, user, "files_bin_restore", body.model_dump(), make)
