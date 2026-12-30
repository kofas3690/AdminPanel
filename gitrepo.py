"""7.9.122: Git in the File manager: a repository's branch and changes, what changed in each file, its history, commit and pull.

git runs on the server as the connected account, and never through sudo, even while sudo is on: a repository's hooks and
settings can start programs, and those must not run as root (and files root makes in .git lock the account out of its own
repository). git itself refuses a repository that belongs to another account, and that is said.

- Looking changes nothing: no locks taken, no fsmonitor, no outside diff or text conversion programs.
- Commit takes the files chosen, whole, as they are on disk; other changes, staged or not, stay as they are. Refused in the
  middle of a merge, rebase and the like. The author is the account's git identity; without one, it is asked for and kept
  for this repository.
- Pull only ever moves the branch forward (--ff-only): when both sides have new commits it changes nothing and says so.
  There is no one to type a password, so a remote that wants one is refused, with what to do.
Administrators only, as the rest of /api/fs."""
import re
from typing import List
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field
import fs
from auth import current_user
from audit import audit
from fs import Conn, conn_dep

router = APIRouter(prefix="/api/fs/git")
MOST = 1000                                          # changed files shown
DIFF_MOST = 400000                                   # characters of a diff
PAGE = 50
ID_RE = re.compile(r"^[0-9a-f]{7,64}$")
EMPTY_TREE = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"  # what a first commit is compared with
STATES = {"MERGE_HEAD": "a merge", "rebase-merge": "a rebase", "rebase-apply": "a rebase", "CHERRY_PICK_HEAD": "a cherry-pick",
          "REVERT_HEAD": "a revert"}
WORDS = {"M": "Changed", "T": "Changed", "A": "New", "D": "Deleted", "R": "Renamed", "C": "Copied"}
DIFF_OPTS = ["--no-color", "--no-ext-diff", "--no-textconv", "-M"]


def git(c, root, args, timeout=60, limit=2000000, write=False):
    env = ["env", "LC_ALL=C.UTF-8", "LANGUAGE=C", "GIT_TERMINAL_PROMPT=0", "GIT_EDITOR=true", "GIT_PAGER=cat"] + ([] if write else ["GIT_OPTIONAL_LOCKS=0"])
    argv = env + ["timeout", str(timeout), "git", "--literal-pathspecs", "-c", "core.quotePath=false"]
    argv += ([] if write else ["-c", "core.fsmonitor=false"]) + ["-C", root] + args
    code, out, err = fs.run(c, argv, timeout=timeout + 20, limit=limit, plain=True)
    if code == 127:
        raise HTTPException(400, "Git is not installed on this server. Install it in the Terminal: sudo apt install git (Fedora: sudo dnf install git)")
    if code == 124:
        raise HTTPException(504, "Git took too long to answer, so it was stopped")
    return code, out, err


def _said(err, otherwise):
    """git's own first lines, without its "error:" and hints."""
    lines = [re.sub(r"^(fatal|error): ", "", x.strip()) for x in err.splitlines() if x.strip() and not x.startswith("hint:")]
    return "; ".join(lines[:4])[:500] or otherwise


def find_root(c, path):
    """(root, git folder) of the repository a folder is in, or ("", "")."""
    code, out, err = git(c, path, ["rev-parse", "--show-toplevel", "--absolute-git-dir"])
    if code == 0:
        lines = out.splitlines()
        if len(lines) == 2 and lines[0].startswith("/"):
            return lines[0], lines[1]
    low = err.lower()
    if "dubious ownership" in low:
        raise HTTPException(403, "This repository belongs to another account, so Git does not open it here. Connect as that account.")
    if "not a git repository" in low or "must be run in a work tree" in low:
        return "", ""
    raise HTTPException(400, _said(err, "Git could not read this folder"))


def need_root(c, path):
    root, gd = find_root(c, fs.clean(path))
    if not root:
        raise HTTPException(400, "This folder is not in a Git repository")
    return root, gd


def parse_status(out):
    """git status --porcelain=v2 --branch -z -> (branch dict, [file dicts])."""
    b = {"head": "", "branch": "", "upstream": "", "ahead": 0, "behind": 0}
    files, recs, i = [], out.split("\0"), 0
    while i < len(recs):
        r = recs[i]
        i += 1
        if r.startswith("# "):
            k, _, v = r[2:].partition(" ")
            if k == "branch.oid":
                b["head"] = "" if v == "(initial)" else v
            elif k == "branch.head":
                b["branch"] = "" if v == "(detached)" else v
            elif k == "branch.upstream":
                b["upstream"] = v
            elif k == "branch.ab":
                m = re.fullmatch(r"\+(\d+) -(\d+)", v)
                if m:
                    b["ahead"], b["behind"] = int(m[1]), int(m[2])
        elif r.startswith("? "):
            files.append({"path": r[2:], "orig": "", "x": "?", "y": "?", "what": "New"})
        elif r.startswith("1 ") or r.startswith("2 "):
            f = r.split(" ", 8 if r[0] == "1" else 9)
            if len(f) != (9 if r[0] == "1" else 10):
                continue
            orig = ""
            if r[0] == "2":
                orig = recs[i] if i < len(recs) else ""
                i += 1
            x, y = f[1][0], f[1][1]
            what = "Deleted" if y == "D" else WORDS.get(x) or WORDS.get(y) or "Changed"
            files.append({"path": f[-1], "orig": orig, "x": x, "y": y, "what": what})
        elif r.startswith("u "):
            f = r.split(" ", 10)
            if len(f) == 11:
                files.append({"path": f[-1], "orig": "", "x": f[1][0], "y": f[1][1], "what": "Conflict"})
    return b, files


def status(c, root):
    code, out, err = git(c, root, ["status", "--porcelain=v2", "--branch", "-z", "--untracked-files=normal"], timeout=120)
    if code != 0:
        raise HTTPException(400, _said(err, "Git could not read the changes"))
    return parse_status(out)


def state_of(c, gd):
    names = list(STATES)
    script = 'cd "$1" || exit 0; shift; for n in "$@"; do [ -e "$n" ] && echo "$n"; done; exit 0'
    _, out, _ = fs.run(c, ["/bin/sh", "-c", script, "sh", gd] + names, timeout=20, plain=True)
    return next((STATES[n] for n in out.split() if n in STATES), "")


def identity(c, root):
    out = {}
    for k in ("name", "email"):
        code, v, _ = git(c, root, ["config", "--get", "user." + k])
        out[k] = v.strip()[:200] if code == 0 else ""
    return out


@router.get("")
def repo(path: str, c: Conn = Depends(conn_dep), panel_user: str = Depends(current_user)):
    """{repo: false}, or {repo, root, branch, head, upstream, ahead, behind, state, files, more, identity, sudo}."""
    root, gd = find_root(c, fs.clean(path))
    if not root:
        return {"repo": False}
    b, files = status(c, root)
    return {"repo": True, "root": root, **b, "state": state_of(c, gd), "files": files[:MOST], "more": len(files) > MOST,
            "count": len(files), "identity": identity(c, root), "sudo": fs.sudo_on(c), "account": c.user}


def _cut(text):
    return {"diff": text[:DIFF_MOST], "cut": len(text) > DIFF_MOST}


@router.get("/diff")
def diff(path: str, file: str, c: Conn = Depends(conn_dep), panel_user: str = Depends(current_user)):
    """What a commit of this file now would change: {diff, cut, folder}."""
    root, _ = need_root(c, path)
    b, files = status(c, root)
    f = next((x for x in files if x["path"] == file), None)
    if f is None:
        raise HTTPException(404, "That file has no changes any more")
    if f["x"] == "?":
        if file.endswith("/"):
            return {"diff": "", "cut": False, "folder": True}
        code, out, err = git(c, root, ["diff", "--no-index", *DIFF_OPTS, "--", "/dev/null", file], limit=DIFF_MOST + 1)
        ok = code in (0, 1)
    else:
        code, out, err = git(c, root, ["diff", *DIFF_OPTS, b["head"] or EMPTY_TREE, "--", file] + ([f["orig"]] if f["orig"] else []), limit=DIFF_MOST + 1)
        ok = code == 0
    if not ok:
        raise HTTPException(400, _said(err, "Git could not compare that file"))
    return {**_cut(out), "folder": False}


@router.get("/log")
def log(path: str, skip: int = 0, c: Conn = Depends(conn_dep), panel_user: str = Depends(current_user)):
    """The branch's commits, newest first: {commits: [{id, author, when, subject, refs}], more}."""
    root, _ = need_root(c, path)
    code, out, err = git(c, root, ["log", "-z", "-n", str(PAGE + 1), f"--skip={max(0, min(skip, 1000000))}", "--no-show-signature",
                                   "--format=%H%x1f%an%x1f%at%x1f%D%x1f%s"])
    if code != 0:
        if "does not have any commits" in err:
            return {"commits": [], "more": False}
        raise HTTPException(400, _said(err, "Git could not read the history"))
    rows = []
    for rec in out.split("\0"):
        f = rec.split("\x1f", 4)
        if len(f) == 5 and f[2].isdigit():
            rows.append({"id": f[0], "author": f[1][:120], "when": int(f[2]), "refs": f[3][:200], "subject": f[4][:300]})
    return {"commits": rows[:PAGE], "more": len(rows) > PAGE}


@router.get("/show")
def show(path: str, id: str, c: Conn = Depends(conn_dep), panel_user: str = Depends(current_user)):
    """One commit: {id, author, email, when, message, diff, cut}; a merge is compared with its first parent."""
    if not ID_RE.match(id):
        raise HTTPException(400, "Not a commit")
    root, _ = need_root(c, path)
    code, out, err = git(c, root, ["show", "--first-parent", "-m", "--no-show-signature", *DIFF_OPTS, "--format=%H%x1f%an%x1f%ae%x1f%at%x1f%B%x1e", id + "^{commit}", "--"],
                         limit=DIFF_MOST + 20000)
    head, sep, patch = out.partition("\x1e")
    f = head.split("\x1f", 4)
    if code != 0 or not sep or len(f) != 5:
        raise HTTPException(404, "That commit is not in this repository")
    return {"id": f[0], "author": f[1][:120], "email": f[2][:200], "when": int(f[3]) if f[3].isdigit() else 0, "message": f[4].strip()[:5000],
            **_cut(patch.lstrip("\n"))}


class CommitBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    path: str
    files: List[str] = Field(min_length=1, max_length=MOST)
    message: str = Field(max_length=5000)
    name: str = Field(default="", max_length=100)        # only when the account has no git identity
    email: str = Field(default="", max_length=200)


@router.post("/commit")
def commit(body: CommitBody, request: Request, c: Conn = Depends(conn_dep), panel_user: str = Depends(current_user)):
    root, gd = need_root(c, body.path)
    msg = body.message.strip()
    if not msg or "\0" in msg:
        raise HTTPException(400, "Write a message that says what this commit changes")
    st = state_of(c, gd)
    if st:
        raise HTTPException(409, f"This repository is in the middle of {st}. Finish or abort it in the Terminal first.")
    _, files = status(c, root)
    by = {f["path"]: f for f in files}
    chosen = [by[p] for p in dict.fromkeys(body.files) if p in by]
    if len(chosen) != len(set(body.files)):
        raise HTTPException(409, "Some of these files have no changes any more. Look again.")
    if any(f["what"] == "Conflict" for f in chosen):
        raise HTTPException(409, "A file with a conflict can't be committed. Resolve it first.")
    who = identity(c, root)
    if not (who["name"] and who["email"]):
        name, email = body.name.strip(), body.email.strip()
        if not name or re.search(r"[<>\n\0]", name) or not re.fullmatch(r"[^\s<>@]+@[^\s<>@]+", email):
            raise HTTPException(400, "Git needs your name and email address for the commit")
        for k, v in (("name", name), ("email", email)):
            code, _, err = git(c, root, ["config", "--local", "user." + k, v], write=True)
            if code != 0:
                raise HTTPException(400, _said(err, "Your name could not be saved in this repository"))
    add = [f["path"] for f in chosen if f["y"] != "."]    # new, changed or deleted on disk and not staged yet
    if add:
        code, _, err = git(c, root, ["add", "-A", "--"] + add, timeout=300, write=True)
        if code != 0:
            raise HTTPException(400, _said(err, "Git could not take these files"))
    paths = [f["path"] for f in chosen] + [f["orig"] for f in chosen if f["orig"] and f["x"] == "R"]
    code, out, err = git(c, root, ["commit", "--only", "--quiet", "-m", msg, "--"] + paths, timeout=300, write=True)
    ip = request.client.host
    audit(panel_user, ip, "fs_git_commit", target=c.user, path=root, files=len(chosen), ok=(code == 0))
    if code != 0:
        raise HTTPException(400, "Not committed: " + _said(err or out, "Git did not say why"))
    _, head, _ = git(c, root, ["rev-parse", "HEAD"])
    return {"ok": True, "id": head.strip(), "files": len(chosen)}


class PullBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    path: str


def pull_problem(err):
    low = err.lower()
    if "not possible to fast-forward" in low or "diverging" in low or "divergent" in low:
        return "Not pulled: this branch and the remote both have new commits, so they need a merge or a rebase. Do that in the Terminal. No files were changed."
    if "would be overwritten" in low:
        return "Not pulled: it would write over changes you have not committed. Commit them first. " + _said(err, "")
    if "could not read username" in low or "could not read password" in low or "authentication failed" in low:
        return ("Not pulled: the remote asks for a user name and password, and no one can type them here. Use an SSH address with a key, "
                "or store a token with git's credential helper in the Terminal.")
    if "host key verification failed" in low:
        return "Not pulled: this account has not connected to that server before. Run git pull once in the Terminal and accept its key."
    if "permission denied (publickey" in low:
        return "Not pulled: the remote did not accept this account's SSH key (or it has a passphrase). Check the key, or pull in the Terminal."
    if "no tracking information" in low or "no such ref was fetched" in low:
        return "Not pulled: this branch does not follow a branch of a remote."
    return "Not pulled: " + _said(err, "Git did not say why")


@router.post("/pull")
def pull(body: PullBody, request: Request, c: Conn = Depends(conn_dep), panel_user: str = Depends(current_user)):
    root, gd = need_root(c, body.path)
    st = state_of(c, gd)
    if st:
        raise HTTPException(409, f"This repository is in the middle of {st}. Finish or abort it in the Terminal first.")
    b, _ = status(c, root)
    if not b["branch"]:
        raise HTTPException(409, "No branch is checked out here (a detached HEAD), so there is nothing to pull into")
    code, out, err = git(c, root, ["pull", "--ff-only", "--quiet"], timeout=300, write=True)
    audit(panel_user, request.client.host, "fs_git_pull", target=c.user, path=root, ok=(code == 0))
    if code != 0:
        raise HTTPException(400, pull_problem(err or out))
    _, head, _ = git(c, root, ["rev-parse", "HEAD"])
    new, n = head.strip(), 0
    if new != b["head"] and b["head"]:
        _, k, _ = git(c, root, ["rev-list", "--count", f"{b['head']}..{new}"])
        n = int(k) if k.strip().isdigit() else 0
    return {"ok": True, "changed": new != b["head"], "commits": n, "id": new}
