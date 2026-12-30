"""7.9.119: the File manager's Compress and Extract, run on the server as the connected account (or root, with sudo).

This file is a program the panel sends to the server's own python3 (`python3 -I -c`), so it reads and writes only what that
account may. Python's tarfile and zipfile do the work, so no zip or unzip program is needed.

- list ARCHIVE: what is in it ({format, files, dirs, links, size, entries, top, unsafe}), without writing anything.
- extract ARCHIVE DEST: into a new folder DEST (never over anything): refused when an entry would land outside DEST (an
  absolute path or ..), when it holds device files, links pointing outside it or more than MOST entries, or when it would
  not fit in the free space. Set-user-id bits are dropped (tarfile's "data" filter where Python has it).
- compress DIR OUT FORMAT NAME...: the names in DIR into OUT (zip or tar.gz), never over anything; links are kept as links
  in a tar.gz and left out of a zip (said).

Every answer is one line of JSON; a refusal is {"error": "..."} with exit status 2."""
import json, os, posixpath, shutil, sys, tarfile, zipfile

MOST = 200000


def out(d, code=0):
    print(json.dumps(d))
    sys.exit(code)


def refuse(msg):
    out({"error": msg}, 2)


def kind_of(path):
    if zipfile.is_zipfile(path):
        return "zip"
    try:
        if tarfile.is_tarfile(path):
            return "tar"
    except (OSError, tarfile.TarError):
        pass
    return ""


def unsafe_name(name):
    n = name.replace("\\", "/")
    if n.startswith("/") or (len(n) > 1 and n[1] == ":"):
        return True
    return ".." in [p for p in n.split("/")]


def link_out(m):
    """A link member pointing outside the folder it is extracted into."""
    base = posixpath.dirname(m.name) if m.issym() else ""
    full = posixpath.normpath(posixpath.join(base, m.linkname))
    return m.linkname.startswith("/") or full == ".." or full.startswith("../")


def safe_member(m):
    return not (unsafe_name(m.name) or m.isdev() or m.isfifo() or ((m.issym() or m.islnk()) and link_out(m)))


def survey(path):
    k = kind_of(path)
    if not k:
        refuse("That is not a zip or tar archive this can open (.zip, .tar, .tar.gz, .tgz, .tar.xz, .tar.bz2)")
    files = dirs = links = 0
    size = 0
    top, unsafe = set(), []
    n = 0
    if k == "zip":
        with zipfile.ZipFile(path) as z:
            for i in z.infolist():
                n += 1
                if n > MOST:
                    refuse(f"It holds more than {MOST:,} entries, so it is not opened here")
                if unsafe_name(i.filename):
                    unsafe.append(i.filename[:200])
                    continue
                if i.is_dir():
                    dirs += 1
                else:
                    files += 1
                    size += i.file_size              # zipfile never writes more than this for an entry
                first = i.filename.replace("\\", "/").lstrip("./").split("/")[0]
                if first:
                    top.add(first)
    else:
        with tarfile.open(path) as t:
            for m in t:
                n += 1
                if n > MOST:
                    refuse(f"It holds more than {MOST:,} entries, so it is not opened here")
                bad = unsafe_name(m.name)
                if m.isdev() or m.isfifo():
                    bad = True
                if m.issym() or m.islnk():
                    links += 1
                    bad = bad or link_out(m)
                if bad:
                    unsafe.append(m.name[:200])
                    continue
                if m.isdir():
                    dirs += 1
                elif m.isfile():
                    files += 1
                    size += m.size
                first = m.name.lstrip("./").split("/")[0]
                if first:
                    top.add(first)
    return {"format": k, "files": files, "dirs": dirs, "links": links, "size": size, "entries": n,
            "top": sorted(top)[:20], "top_count": len(top), "unsafe": unsafe[:20], "unsafe_count": len(unsafe)}


def extract(path, dest):
    info = survey(path)
    if info["unsafe_count"]:
        refuse(f"Not extracted: {info['unsafe_count']} entries would land outside the folder or are device files or links out of it "
               f"(for example {info['unsafe'][0]})")
    if os.path.lexists(dest):
        refuse(f"{posixpath.basename(dest)} is there already: choose another folder name")
    parent = posixpath.dirname(dest) or "/"
    free = shutil.disk_usage(parent).free
    if info["size"] > free * 0.95:
        refuse(f"It would take {info['size']:,} bytes, but only {free:,} are free there")
    os.mkdir(dest, 0o755)
    try:
        if info["format"] == "zip":
            with zipfile.ZipFile(path) as z:
                for i in z.infolist():
                    z.extract(i, dest)
                    mode = (i.external_attr >> 16) & 0o777        # its permissions, never set-user-id
                    if mode and not i.is_dir():
                        os.chmod(os.path.join(dest, i.filename), mode & ~0o022 | 0o600)
        else:
            with tarfile.open(path) as t:
                if hasattr(tarfile, "data_filter"):
                    t.extractall(dest, filter="data")  # nosec B202: the "data" filter refuses anything outside dest, devices and links out
                else:                                # an older Python: each member checked again as it is read
                    members = []
                    for m in t:
                        if not safe_member(m):
                            raise ValueError(f"{m.name} would land outside the folder")
                        m.mode &= 0o777
                        members.append(m)
                    t.extractall(dest, members=members)  # nosec B202: every member checked by safe_member just above
    except Exception as e:
        refuse(f"Extracting stopped: {e}"[:300] + f". What was extracted so far is in {posixpath.basename(dest)}.")
    return {"files": info["files"], "dirs": info["dirs"], "size": info["size"], "dest": dest}


def compress(folder, outp, fmt, names):
    if os.path.lexists(outp):
        refuse(f"{posixpath.basename(outp)} is there already: choose another name")
    for n in names:
        if "/" in n or n in ("", ".", ".."):
            refuse("Choose items in this folder")
        if not os.path.lexists(os.path.join(folder, n)):
            refuse(f"{n} is not there any more")
    files, skipped = 0, 0
    os.chdir(folder)
    try:
        if fmt == "zip":
            with zipfile.ZipFile(outp, "x", zipfile.ZIP_DEFLATED, allowZip64=True) as z:
                for n in names:
                    for root, dirs, fl in (os.walk(n, followlinks=False) if os.path.isdir(n) and not os.path.islink(n) else [("", [], [n])]):
                        for d in list(dirs):
                            if os.path.islink(os.path.join(root, d)):
                                skipped += 1
                                dirs.remove(d)
                        if root:
                            z.write(root)
                        for f in fl:
                            p = os.path.join(root, f) if root else f
                            if os.path.islink(p) or not os.path.isfile(p):
                                skipped += 1
                                continue
                            if os.path.abspath(p) == os.path.abspath(outp):
                                continue
                            z.write(p)
                            files += 1
        else:
            def count(ti):
                nonlocal files
                if os.path.abspath(ti.name) == os.path.abspath(outp):
                    return None
                if ti.isfile():
                    files += 1
                return ti
            with tarfile.open(outp, "x:gz") as t:
                for n in names:
                    t.add(n, filter=count)
    except Exception as e:
        try:
            os.remove(outp)
        except OSError:
            pass
        refuse(f"Compressing stopped: {e}"[:300])
    return {"path": outp, "size": os.path.getsize(outp), "files": files, "skipped_links": skipped}


def main(a):
    if a[:1] == ["list"] and len(a) == 2:
        out(survey(a[1]))
    if a[:1] == ["extract"] and len(a) == 3:
        out(extract(a[1], a[2]))
    if a[:1] == ["compress"] and len(a) >= 5 and a[3] in ("zip", "tar.gz"):
        out(compress(a[1], a[2], a[3], a[4:]))
    refuse("Unknown request")


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except SystemExit:
        raise
    except (OSError, tarfile.TarError, zipfile.BadZipFile, EOFError) as e:
        refuse(str(e)[:300] or "It could not be read")
