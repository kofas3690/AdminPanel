"""7.9.123: the File manager's recycle bin: a program the panel sends to the server's own python3 (`python3 -I -c`), run as
the connected account for that account's bin, or as root (with sudo) for root's. Each bin is used only by its owner.

It is the desktops' own bin (the freedesktop.org Trash layout), so a desktop on the server shows the same items:
~/.local/share/Trash with files/ and info/. Items are only ever renamed, never copied, so an item on another disk goes to
.Trash-UID at the top of that disk, and where the account may not make one, it says so ("disk") and nothing is moved.

- put PATH...: into the bin. Nothing is written over; the item keeps its owner and permissions.
- list: what is in it, and first removes for good what the panel put there more than DAYS days ago (never what a desktop
  put there).
- restore RENAME BIN NAME [BIN NAME ...]: back where it was, never over anything; RENAME 1: beside what is there now.
- purge BIN NAME [BIN NAME ...], or purge all: for good.

Every answer is one line of JSON."""
import ctypes, errno, json, os, pwd, shutil, stat, sys, time
from urllib.parse import quote, unquote

DAYS = 30
SHOW = 1000
UID = os.geteuid()
HOME = pwd.getpwuid(UID).pw_dir
MAIN = os.path.join(HOME, ".local/share/Trash")
OTHERS = os.path.join(MAIN, "adminpanel-disks")       # the .Trash-UID folders used on other disks, one a line
START = time.monotonic()


def clean(s):
    return s.encode("utf-8", "replace").decode()


def why(e):
    n = getattr(e, "errno", None)
    return {errno.EACCES: "Permission denied", errno.EPERM: "Permission denied", errno.ENOENT: "It is not there any more",
            errno.EBUSY: "It is in use (something is mounted there)", errno.EROFS: "That disk is read-only", errno.ENOSPC: "The disk is full",
            errno.ENOTEMPTY: "The folder is not empty", errno.EXDEV: "It is on another disk"}.get(n) or clean(str(e))[:200]


def move(a, b):
    """Rename that never writes over b."""
    try:
        fn = ctypes.CDLL(None, use_errno=True).renameat2
    except (OSError, AttributeError):
        fn = None
    if fn is not None:
        if fn(-100, os.fsencode(a), -100, os.fsencode(b), 1) == 0:        # AT_FDCWD, RENAME_NOREPLACE
            return
        n = ctypes.get_errno()
        if n not in (errno.EINVAL, errno.ENOSYS):
            raise OSError(n, os.strerror(n))
    if os.path.lexists(b):                           # a file system without it
        raise FileExistsError(errno.EEXIST, "There is something there already")
    os.rename(a, b)


def usable(d, make):
    """A bin that is this account's own folder, for it alone; with make, made when missing."""
    if make:
        os.makedirs(os.path.dirname(d), mode=0o700, exist_ok=True)
        try:
            os.mkdir(d, 0o700)
        except FileExistsError:
            pass
    for p in (d, d + "/files", d + "/info"):
        if make and p != d:
            try:
                os.mkdir(p, 0o700)
            except FileExistsError:
                pass
        try:
            st = os.lstat(p)
        except OSError:
            return False
        if not stat.S_ISDIR(st.st_mode) or st.st_uid != UID:
            return False
    if make:
        os.chmod(d, 0o700)
    return True


def bins():
    out = [MAIN] if usable(MAIN, False) else []
    try:
        with open(OTHERS) as f:
            for ln in dict.fromkeys(f.read().splitlines()):
                if ln.startswith("/") and os.path.basename(ln) == f".Trash-{UID}" and ln not in out and usable(ln, False):
                    out.append(ln)
    except OSError:
        pass
    return out


def bin_for(parent):
    """The bin on the same disk as this folder, or None when there can be none."""
    dev = os.stat(parent).st_dev
    try:
        if not usable(MAIN, True):
            return None
    except OSError:
        return None
    if os.stat(MAIN).st_dev == dev:
        return MAIN
    top = parent
    while top != "/" and os.stat(os.path.dirname(top)).st_dev == dev:
        top = os.path.dirname(top)
    d = os.path.join(top, f".Trash-{UID}")
    try:
        if not usable(d, True):
            return None
    except OSError:
        return None
    if d not in bins():
        with open(OTHERS, "a") as f:
            f.write(d + "\n")
    return d


def size_of(p, budget=3.0):
    """Bytes in it, or -1 when counting takes too long."""
    now = time.monotonic()
    end = min(now + budget, START + 15)              # and 15 seconds in all
    if now > end:
        return -1
    try:
        st = os.lstat(p)
    except OSError:
        return -1
    total = st.st_blocks * 512
    if stat.S_ISDIR(st.st_mode):
        for root, dirs, files in os.walk(p):
            for n in dirs + files:
                try:
                    total += os.lstat(os.path.join(root, n)).st_blocks * 512
                except OSError:
                    pass
            if time.monotonic() > end:
                return -1
    return total


def put(paths):
    done, failed = [], []
    for p in paths:
        try:
            parent = os.path.realpath(os.path.dirname(p))
            src = os.path.join(parent, os.path.basename(p))
            os.lstat(src)
            if os.path.ismount(src) and not os.path.islink(src):
                raise OSError(errno.EBUSY, "")
            if any((src + "/").startswith(b + "/") for b in [MAIN] + bins()):
                raise ValueError("It is in the recycle bin already. Open the recycle bin to delete it for good.")
            if any((b + "/").startswith(src + "/") for b in [MAIN]) and not os.path.islink(src):
                raise ValueError("The recycle bin is inside it")
            d = bin_for(parent)
            if d is None:
                failed.append({"path": clean(p), "why": "This account can't have a recycle bin on that disk", "disk": True})
                continue
            top = os.path.dirname(d)
            where = src if d == MAIN else os.path.relpath(src, top)
            size, base, n = size_of(src), os.path.basename(src), 1
            while True:                              # a name of its own: the info file is made first, and only once
                name = base if n == 1 else f"{base[:200]}.{n}"
                info = f"{d}/info/{name}.trashinfo"
                try:
                    fd = os.open(info, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
                except FileExistsError:
                    n += 1
                    continue
                with os.fdopen(fd, "w") as f:
                    f.write(f"[Trash Info]\nPath={quote(os.fsencode(where))}\nDeletionDate={time.strftime('%Y-%m-%dT%H:%M:%S')}\nX-AdminPanel=1\nX-Size={size}\n")
                try:
                    move(src, f"{d}/files/{name}")
                except FileExistsError:
                    os.remove(info)
                    n += 1
                    continue
                except OSError:
                    os.remove(info)
                    raise
                break
            done.append({"path": clean(p), "bin": clean(d), "name": clean(name)})
        except (OSError, ValueError) as e:
            failed.append({"path": clean(p), "why": why(e), "disk": getattr(e, "errno", 0) == errno.EXDEV})
    return {"moved": done, "failed": failed}


def read_info(d, name):
    """{path, when, ours, size} of an item; path is "" when its info is missing or odd."""
    out = {"path": "", "when": 0, "ours": False, "size": None}
    try:
        with open(f"{d}/info/{name}.trashinfo", errors="surrogateescape") as f:
            kv = dict(ln.rstrip("\n").split("=", 1) for ln in f if "=" in ln)
    except OSError:
        return out
    p = unquote(kv.get("Path", ""), errors="surrogateescape")
    if p and "\0" not in p:
        p = os.path.normpath(p if p.startswith("/") else os.path.join(os.path.dirname(d), p))
        out["path"] = p if p.startswith("/") and p != "/" else ""
    try:
        out["when"] = int(time.mktime(time.strptime(kv.get("DeletionDate", "")[:19], "%Y-%m-%dT%H:%M:%S")))
    except (ValueError, OverflowError):
        pass
    out["ours"] = kv.get("X-AdminPanel") == "1"
    if kv.get("X-Size", "").isdigit():
        out["size"] = int(kv["X-Size"])
    return out


def erase(d, name):
    p = f"{d}/files/{name}"

    def again(fn, path, exc):                        # a read-only folder inside: made writable, then once more
        if not os.path.lexists(path):
            return
        if UID == 0:                                 # never root's trouble, and root changes no permissions on the way
            raise exc[1]
        os.chmod(os.path.dirname(path), 0o700)
        if fn is not os.rmdir and os.path.isdir(path) and not os.path.islink(path):
            os.chmod(path, 0o700)
            shutil.rmtree(path)
        else:
            fn(path)
    if os.path.isdir(p) and not os.path.islink(p):
        shutil.rmtree(p, onerror=again)
    elif os.path.lexists(p):
        os.remove(p)
    try:
        os.remove(f"{d}/info/{name}.trashinfo")
    except FileNotFoundError:
        pass


def listing():
    now, items, expired = time.time(), [], 0
    found = [(d, n) for d in bins() for n in os.listdir(d + "/files")]
    for d, name in found:
        i = read_info(d, name)
        if i["ours"] and 0 < i["when"] < now - DAYS * 86400:
            try:
                erase(d, name)
                expired += 1
                continue
            except OSError:
                pass
        items.append((i["when"], d, name, i))
    items.sort(key=lambda x: -x[0])
    out = []
    for w, d, name, i in items[:SHOW]:
        p = f"{d}/files/{name}"
        try:
            m = os.lstat(p).st_mode
        except OSError:
            continue
        size = i["size"]
        if size is None:
            size = size_of(p, 1.0)
        out.append({"bin": clean(d), "name": clean(name), "path": clean(i["path"]), "when": w, "size": size, "dir": stat.S_ISDIR(m),
                    "days": max(0, DAYS - int((now - w) // 86400)) if i["ours"] and w else None})
    return {"items": out, "count": len(items), "expired": expired, "days": DAYS}


def chosen(args):
    ok = bins()
    for d, name in zip(args[::2], args[1::2]):
        if d not in ok or "/" in name or name in ("", ".", "..") or not os.path.lexists(f"{d}/files/{name}"):
            yield None, name
        else:
            yield d, name


def restore(rename, args):
    done, failed = [], []
    for d, name in chosen(args):
        if d is None:
            failed.append({"name": clean(name), "why": "It is not in the bin any more", "there": False})
            continue
        path = read_info(d, name)["path"]
        try:
            if not path:
                raise ValueError("The bin does not say where it came from")
            os.makedirs(os.path.dirname(path), exist_ok=True)
            to, n = path, 1
            while True:
                try:
                    move(f"{d}/files/{name}", to)
                    break
                except FileExistsError:
                    if not rename or n > 99:
                        raise
                    root, ext = os.path.splitext(path)
                    to = f"{root} (restored{'' if n == 1 else ' ' + str(n)}){ext}"
                    n += 1
            try:
                os.remove(f"{d}/info/{name}.trashinfo")
            except FileNotFoundError:
                pass
            done.append(clean(to))
        except FileExistsError:
            failed.append({"name": clean(name), "why": f"There is something at {clean(path)} now", "there": True})
        except (OSError, ValueError) as e:
            failed.append({"name": clean(name), "why": why(e), "there": False})
    return {"restored": done, "failed": failed}


def purge(args):
    if args == ["all"]:
        args = [x for d in bins() for n in os.listdir(d + "/files") for x in (d, n)]
    n, failed = 0, []
    for d, name in chosen(args):
        if d is None:
            continue
        try:
            erase(d, name)
            n += 1
        except OSError as e:
            failed.append({"name": clean(name), "why": why(e)})
    return {"removed": n, "failed": failed}


def main(a):
    os.umask(0o077)
    if a[:1] == ["put"] and len(a) > 1:
        return put(a[1:])
    if a == ["list"]:
        return listing()
    if a[:1] == ["restore"] and len(a) >= 4:
        os.umask(0o022)                              # a folder made again on the way back is an ordinary one
        return restore(a[1] == "1", a[2:])
    if a[:1] == ["purge"] and len(a) >= 2:
        return purge(a[1:])
    return {"error": "Unknown request"}


if __name__ == "__main__":
    try:
        print(json.dumps(main(sys.argv[1:])))
    except OSError as e:
        print(json.dumps({"error": "The recycle bin could not be used: " + why(e)}))
