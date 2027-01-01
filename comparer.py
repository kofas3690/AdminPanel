"""7.9.134: two files side by side in the File manager, and copying changes from one to the other.

- Compare reads both and gives the places where they differ, each with a number; nothing is written. Line endings and a
  missing last line break are told apart from the text, so a Windows file and a Linux file with the same text say so and do
  not show every line as changed. With space=True, lines that differ only in spaces and tabs count as the same.
- Save takes the numbers to copy and the version each file had then. A file that changed since is left alone. The
  differences are worked out here again, so what is written is what was shown. Copied lines get the line endings of the file
  they go to.
- Writing and Undo are those of Replace in files (replacer.py): the old version is kept first or the file is not changed,
  and with sudo on, system files are checked, those with one check together.
UTF-8 text files up to the editor's size."""
import difflib, re
from typing import List
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field
import fs, replacer
from auth import current_user
from audit import audit
from fs import Conn, conn_dep

router = APIRouter(prefix="/api/fs/compare")
AROUND = 3                                           # lines shown around each change
ROWS = 4000                                          # rows shown; the counts are always whole
EASY = 3000                                          # lines in both up to which every line counts when matching


class What(BaseModel):
    model_config = ConfigDict(extra="forbid")
    a: str = Field(min_length=1, max_length=4096)
    b: str = Field(min_length=1, max_length=4096)
    space: bool = False                              # lines that differ only in spaces and tabs are the same


class SaveBody(What):
    version_a: str = Field(max_length=60)
    version_b: str = Field(max_length=60)
    to_a: List[int] = Field(default_factory=list, max_length=300000)
    to_b: List[int] = Field(default_factory=list, max_length=300000)
    force: bool = False                              # although a check fails (never for sudoers)


def split(text):
    """[(line, its line ending)]: "\\n", "\\r\\n", or "" for a last line without one."""
    out = [(x[:-1], "\r\n") if x.endswith("\r") else (x, "\n") for x in text.split("\n")]
    last = text.rsplit("\n", 1)[-1]
    return out[:-1] + ([(last, "")] if last else [])


def ending(lines):
    """The line ending most of them have."""
    crlf = sum(e == "\r\n" for _, e in lines)
    return "\r\n" if crlf * 2 > len(lines) else "\n"


def changes(a, b, space):
    """[(a from, a to, b from, b to)] and the lines both have between them, as difflib's opcodes."""
    key = (lambda s: re.sub(r"[ \t]+", " ", s).strip(" ")) if space else (lambda s: s)
    x, y = [key(s) for s, _ in a], [key(s) for s, _ in b]
    lo = 0                                           # the same start and end go first: most files differ in a few places
    while lo < min(len(x), len(y)) and x[lo] == y[lo]:
        lo += 1
    hi = 0
    while hi < min(len(x), len(y)) - lo and x[len(x) - 1 - hi] == y[len(y) - 1 - hi]:
        hi += 1
    mx, my = x[lo:len(x) - hi], y[lo:len(y) - hi]
    sm = difflib.SequenceMatcher(None, mx, my, autojunk=len(mx) + len(my) > EASY)      # so two long odd files can't take minutes
    return [(i1 + lo, i2 + lo, j1 + lo, j2 + lo) for tag, i1, i2, j1, j2 in sm.get_opcodes() if tag != "equal"]


def rows_of(a, b, diffs):
    """The groups of rows to show: {n: the change's number or null, op, a, b, an, bn}; and whether there are more."""
    groups, rows, count = [], [], 0

    def same(i1, i2, j1):
        return [{"n": None, "op": "same", "a": a[i][0], "b": b[j1 + i - i1][0], "an": i + 1, "bn": j1 + i - i1 + 1} for i in range(i1, i2)]
    for n, (i1, i2, j1, j2) in enumerate(diffs):
        pi, pj = (diffs[n - 1][1], diffs[n - 1][3]) if n else (0, 0)
        gap = i1 - pi
        if n and gap <= 2 * AROUND:
            rows += same(pi, i1, pj)
        else:
            if n:
                rows += same(pi, pi + AROUND, pj)
                groups.append(rows)
            k = min(AROUND, gap)
            rows = same(i1 - k, i1, j1 - k)
        here = max(i2 - i1, j2 - j1)
        if count + here > ROWS:
            if rows:
                groups.append(rows)
            return groups, n
        count += here
        for k in range(here):
            i, j = i1 + k, j1 + k
            x, y = a[i][0] if i < i2 else None, b[j][0] if j < j2 else None
            rows.append({"n": n, "op": "chg" if x is not None and y is not None else "del" if y is None else "add", "a": x, "b": y,
                         "an": i + 1 if x is not None else None, "bn": j + 1 if y is not None else None})
    if diffs:
        i, j = diffs[-1][1], diffs[-1][3]
        rows += same(i, min(i + AROUND, len(a)), j)
        groups.append(rows)
    return groups, len(diffs)


def take(target, source, diffs, which, flip):
    """target's text with the changes numbered in which taken from source. flip: target is b, source is a."""
    eol, out, at = ending(target), [], 0
    for n, d in enumerate(diffs):
        if n not in which:
            continue
        s1, s2, t1, t2 = d if flip else (d[2], d[3], d[0], d[1])
        out += target[at:t1] + [(x, eol if e else "") for x, e in source[s1:s2]]
        at = t2
    out += target[at:]
    return "".join(x + (e or (eol if k < len(out) - 1 else "")) for k, (x, e) in enumerate(out))


def both(c, body):
    with fs.sftp_for(c) as s:
        got = []
        for path in (body.a, body.b):
            try:
                got.append(replacer.load(c, s, path))
            except Exception as e:
                why = replacer.why_not(e)
                if why is None:
                    raise
                raise HTTPException(400, f"{path.rsplit('/', 1)[-1]}: {why}")
    if got[0][0] == got[1][0]:
        raise HTTPException(400, "These are the same file")
    return got


@router.post("")
def compare(body: What, request: Request, c: Conn = Depends(conn_dep), panel_user: str = Depends(current_user)):
    """{a, b: {path, version, lines, crlf, ended, check}, count, shown, only_a, only_b, groups, same}; same: the two files
    are the same to the last byte."""
    try:
        (pa, va, ta), (pb, vb, tb) = both(c, body)
    except Exception as e:
        fs.fail(e)
    a, b = split(ta), split(tb)
    diffs = changes(a, b, body.space)
    groups, shown = rows_of(a, b, diffs)
    audit(panel_user, request.client.host, "fs_compare", target=fs.who(c), path=pa, against=pb, changes=len(diffs))

    def side(p, v, lines):
        chk = fs.checker(p) if fs.sudo_on(c) else None
        return {"path": p, "version": v, "lines": len(lines), "crlf": ending(lines) == "\r\n", "ended": not lines or bool(lines[-1][1]), "check": chk[1] if chk else ""}
    return {"a": side(pa, va, a), "b": side(pb, vb, b), "count": len(diffs), "shown": shown, "same": ta == tb, "groups": groups,
            "only_a": sum(d[1] - d[0] for d in diffs), "only_b": sum(d[3] - d[2] for d in diffs)}


@router.post("/save")
def save(body: SaveBody, request: Request, c: Conn = Depends(conn_dep), panel_user: str = Depends(current_user)):
    """{results} as Replace in files gives them, for the one or two files changed."""
    to_a, to_b = set(body.to_a), set(body.to_b)
    if not to_a and not to_b:
        raise HTTPException(400, "No change is marked to copy")
    if to_a & to_b:
        raise HTTPException(400, "A change can be copied one way only")
    try:
        (pa, va, ta), (pb, vb, tb) = both(c, body)
        if va != body.version_a or vb != body.version_b:
            raise HTTPException(409, "One of the files changed since they were compared. Compare them again.")
        a, b = split(ta), split(tb)
        diffs = changes(a, b, body.space)
        if min(to_a | to_b) < 0 or max(to_a | to_b) >= len(diffs):
            raise HTTPException(400, "There is no such change")
        jobs = []
        for which, p, v, old, new in ((to_a, pa, va, ta, lambda: take(a, b, diffs, to_a, False)), (to_b, pb, vb, tb, lambda: take(b, a, diffs, to_b, True))):
            text = new() if which else old
            if len(text.encode()) > fs.MAX_EDIT:
                raise HTTPException(413, f"{p.rsplit('/', 1)[-1]} would be larger than 256 KB")
            if text != old:
                jobs.append((p, v, text))
        out = replacer.change(c, request, panel_user, jobs, body.force)
    except Exception as e:
        fs.fail(e)
    res = list(out.values())
    audit(panel_user, request.client.host, "fs_compare_save", target=fs.who(c), path=pa, against=pb, to_first=len(to_a), to_second=len(to_b),
          files=sum(r["ok"] for r in res), failed=sum(not r["ok"] for r in res), forced=body.force)
    return {"results": res}
