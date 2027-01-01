"""7.9.131: replacing text in many files at once, from a Containing search in the File manager.

- Preview reads the files and gives every line that would change; nothing is written. The text is what was typed, never a
  pattern, and stays on one line.
- Replace takes the files of a preview with the version each had then. One that changed since is left alone. The new text is
  worked out here again, so what is written is what the preview showed.
- Each file goes through the editor's own save (fs.write_text): the old version is kept first, and a file whose old version
  can't be kept is not changed; with sudo on, system files are checked. Files that are checked together once they are in
  place (all of nginx's, say) are changed together, checked once, and all put back when the check fails: one of them alone
  could fail only because the others still have the old name.
- Undo puts the kept versions back the same way, for files not changed since.
UTF-8 text files up to the editor's size only. Never Git's own files (.git) or the kept versions themselves."""
import re, stat
from typing import List
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field
import fs
from auth import current_user
from audit import audit
from fs import Conn, conn_dep

router = APIRouter(prefix="/api/fs/replace")
MOST = 200                                           # files in one go
LINES = 300                                          # lines shown of one file, and
ALL_LINES = 4000                                     # of all of them; the counts are always whole
AROUND = 60                                          # characters shown around a change in a long line


class What(BaseModel):
    model_config = ConfigDict(extra="forbid")
    find: str = Field(min_length=1, max_length=200)
    put: str = Field(default="", max_length=1000)
    match_case: bool = False
    whole: bool = False                              # whole words only


class PreviewBody(What):
    paths: List[str] = Field(min_length=1, max_length=MOST)


class Seen(BaseModel):
    model_config = ConfigDict(extra="forbid")
    path: str = Field(max_length=4096)
    version: str = Field(max_length=60)


class ApplyBody(What):
    files: List[Seen] = Field(min_length=1, max_length=MOST)
    force: bool = False                              # although a check fails (never for sudoers)


class Kept(Seen):
    id: str = Field(max_length=20)


class UndoBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    files: List[Kept] = Field(min_length=1, max_length=MOST)


def pattern(b):
    for t in (b.find, b.put):
        if re.search(r"[\n\r\0]", t):
            raise HTTPException(400, "Both texts have to be on one line")
    if b.find == b.put:
        raise HTTPException(400, "The new text is the same as the old one")
    p = re.escape(b.find)
    if b.whole:
        p = rf"(?<!\w){p}(?!\w)"
    return re.compile(p, 0 if b.match_case else re.I)


def swap(rx, put, text):
    """(the new text, how many)"""
    return rx.subn(lambda _: put, text)


def pieces(rx, line):
    """[[text, 1 for what goes, else 0]]: one line, long stretches without a change cut in their middle."""
    out, at = [], 0
    ms = list(rx.finditer(line))
    for n, m in enumerate(ms + [None]):
        plain = line[at:m.start() if m else len(line)]
        first, last = n == 0, m is None
        if len(plain) > 2 * AROUND:
            plain = ("" if first else plain[:AROUND]) + "\u2026" + ("" if last else plain[-AROUND:])
        if plain:
            out.append([plain, 0])
        if m:
            out.append([m[0], 1])
            at = m.end()
        if len(out) > 200:
            out.append(["\u2026", 0])
            break
    return out


def load(c, s, path):
    """(the real path, version, text) of a file that can be changed here; ValueError says why not."""
    p = fs.real_path(s, fs.clean(path))
    st = s.stat(p)
    if not stat.S_ISREG(st.st_mode or 0):
        raise ValueError("Not a regular file")
    if "/.git/" in p:
        raise ValueError("One of Git's own files")
    if any(p.startswith(d + "/") for d in (fs.BACKUPS, c.home.rstrip("/") + "/" + fs.VERSIONS)):
        raise ValueError("A kept version")
    if (st.st_size or 0) > fs.MAX_EDIT:
        raise ValueError("Larger than 256 KB")
    with s.open(p, "rb") as f:
        data = f.read(fs.MAX_EDIT + 1)
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        text = "\0"
    if "\0" in text:
        raise ValueError("Not UTF-8 text")
    return p, fs.version_of(st), text


def unique(paths):
    return list(dict.fromkeys(paths))


def why_not(e):
    if isinstance(e, HTTPException):
        return e.detail if isinstance(e.detail, str) else e.detail.get("message", "Not changed")
    if isinstance(e, ValueError):
        return str(e)
    if isinstance(e, PermissionError):
        return "No permission"
    if isinstance(e, FileNotFoundError):
        return "Not there any more"
    return None


def group_of(c, p):
    """The check that files share once they are in place ("nginx -t"), or ""."""
    chk = fs.checker(p) if fs.sudo_on(c) else None
    return chk[1] if chk and chk[0] == "post" else ""


@router.post("/preview")
def preview(body: PreviewBody, request: Request, c: Conn = Depends(conn_dep), panel_user: str = Depends(current_user)):
    """{files: [{path, version, count, check, lines: [{line, parts: [[text, goes]]}], more}], skipped: [{path, why}], count}"""
    rx = pattern(body)
    files, skipped, left, total, seen = [], [], ALL_LINES, 0, set()
    try:
        with fs.sftp_for(c) as s:
            for path in unique(body.paths):
                try:
                    p, version, text = load(c, s, path)
                except Exception as e:
                    why = why_not(e)
                    if why is None:
                        raise
                    skipped.append({"path": path, "why": why})
                    continue
                if p in seen:
                    continue
                seen.add(p)
                _, count = swap(rx, body.put, text)
                if not count:
                    continue
                total += count
                lines, more = [], False
                for n, ln in enumerate(text.split("\n"), 1):
                    if not rx.search(ln):
                        continue
                    if len(lines) >= min(LINES, left):
                        more = True
                        break
                    lines.append({"line": n, "parts": pieces(rx, ln.rstrip("\r"))})
                left -= len(lines)
                chk = fs.checker(p) if fs.sudo_on(c) else None
                files.append({"path": p, "version": version, "count": count, "check": chk[1] if chk else "", "lines": lines, "more": more})
    except Exception as e:
        fs.fail(e)
    audit(panel_user, request.client.host, "fs_replace_preview", target=fs.who(c), files=len(files), count=total)
    return {"files": files, "skipped": skipped, "count": total}


def one(c, request, panel_user, job, force):
    """One file through the editor's save: its result."""
    path, version, text = job
    try:
        r = fs.write_text(fs.WriteBody(path=path, text=text, version=version, force=force, keep=True), request, c, panel_user)
    except HTTPException as e:
        d = e.detail if isinstance(e.detail, dict) else {}
        return {"path": path, "ok": False, "why": why_not(e), "check": d.get("check", ""), "output": d.get("output", ""), "force": bool(d.get("force"))}
    b = r["backup"]
    return {"path": path, "ok": True, "version": r["version"], "id": ("s" if b.startswith(fs.BACKUPS + "/") else "p") + b[-15:], "note": r["note"], "reload": r["reload"]}


def together(c, request, panel_user, jobs, force):
    """Files with one check after they are in place: all of them, or none."""
    chk = fs.checker(jobs[0][0])
    base_ok, base_text, there = fs._check(c, chk[2], jobs[0][0])
    note = "" if there and base_ok else f"Not checked: {chk[1].split()[0]} is not on this server." if not there else \
        f"{chk[1]} already found a problem before this, so it did not stop the change:\n{base_text}"
    olds, done, bad = {}, [], None
    with fs.sftp_for(c) as s:
        for j in jobs:
            with s.open(j[0], "rb") as f:
                olds[j[0]] = f.read(fs.MAX_EDIT + 1)
    for j in jobs:
        r = one(c, request, panel_user, j, True)     # without its own check: that comes once, below
        if not r["ok"]:
            bad = {"why": f"{r['why']} ({j[0]})", "check": "", "output": "", "force": False}
            break
        done.append(r)
    if not bad and not note and not force:
        ok, text, _ = fs._check(c, chk[2], jobs[0][0])
        if not ok:
            bad = {"why": f"{chk[1]} found a problem with the new text, so " + ("the old text was put back." if len(jobs) == 1 else f"all {len(jobs)} files were put back."), "check": chk[1], "output": text, "force": True}
    if bad:
        with fs.sftp_for(c) as s:
            for r in done:
                with s.open(r["path"], "wb") as f:
                    f.write(olds[r["path"]])
        audit(panel_user, request.client.host, "fs_replace_back", target=fs.who(c), files=len(done), check=bad["check"])
        with fs.sftp_for(c) as s:
            return [{"path": j[0], "ok": False, "version": fs.version_of(s.stat(j[0])), **bad} for j in jobs]
    for r in done:
        r["note"] = note or ("Not checked, as asked." if force else "")
        r["reload"] = fs.reload_of(r["path"]) if not note and not force else None
    return done


def change(c, request, panel_user, jobs, force):
    groups, singles, out = {}, [], {}
    for j in jobs:
        g = group_of(c, j[0])
        (groups.setdefault(g, []) if g else singles).append(j)
    for g in groups.values():
        for r in together(c, request, panel_user, g, force):
            out[r["path"]] = r
    for j in singles:
        chk = fs.checker(j[0]) if fs.sudo_on(c) else None
        out[j[0]] = one(c, request, panel_user, j, force and bool(chk) and chk[1] != "visudo -c")
    return out


def prepare(c, given, make):
    """({real path: job}, [results of those that can't be changed]); make(real path, text) gives the new text."""
    jobs, no = {}, []
    with fs.sftp_for(c) as s:
        for f in given:
            try:
                p, version, text = load(c, s, f.path)
                if version != f.version:
                    raise ValueError("Changed since the preview")
                new = make(f, p, text)
                if len(new.encode()) > fs.MAX_EDIT:
                    raise ValueError("It would be larger than 256 KB")
            except Exception as e:
                why = why_not(e)
                if why is None:
                    raise
                no.append({"path": f.path, "ok": False, "why": why, "check": "", "output": "", "force": False})
                continue
            if new != text:
                jobs.setdefault(p, (p, version, new))
    return list(jobs.values()), no


@router.post("")
def apply(body: ApplyBody, request: Request, c: Conn = Depends(conn_dep), panel_user: str = Depends(current_user)):
    """{results: [{path, ok, version, id, note, reload} or {path, ok: false, why, check, output, force}]}; id: the kept version."""
    rx = pattern(body)
    try:
        jobs, no = prepare(c, body.files, lambda f, p, text: swap(rx, body.put, text)[0])
        out = change(c, request, panel_user, jobs, body.force)
    except Exception as e:
        fs.fail(e)
    res = list(out.values()) + no
    audit(panel_user, request.client.host, "fs_replace", target=fs.who(c), files=sum(r["ok"] for r in res), failed=sum(not r["ok"] for r in res), forced=body.force)
    return {"results": res}


@router.post("/undo")
def undo(body: UndoBody, request: Request, c: Conn = Depends(conn_dep), panel_user: str = Depends(current_user)):
    """The kept versions back, for files that are as the replace left them. {results} as above."""
    try:
        jobs, no = prepare(c, body.files, lambda f, p, text: fs._text_of(c, fs._copy_path(c, p, f.id)[1], fs.MAX_EDIT))
        out = change(c, request, panel_user, jobs, False)
    except Exception as e:
        fs.fail(e)
    res = list(out.values()) + no
    audit(panel_user, request.client.host, "fs_replace_undo", target=fs.who(c), files=sum(r["ok"] for r in res), failed=sum(not r["ok"] for r in res))
    return {"results": res}
