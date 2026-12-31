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
- 7.9.124: Fetch and Push. Push sends the current branch to the branch it follows (or makes it on the remote and follows
  it), never with force: when the remote has commits this one lacks, it is refused and said.
- 7.9.124: Branches: switch to one (a remote's too) or make a new one. git refuses a switch that would write over changes.
- 7.9.124: Discard puts files back as in the last commit. What was there is never lost: a changed file is first kept in the
  account's versions (the editor's History), a new one goes to its recycle bin; a file that can't be kept is not touched.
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
    return scrub("; ".join(lines[:4]))[:500] or otherwise


def scrub(text):
    """Without the user name, password or token an address may carry."""
    return re.sub(r"([A-Za-z][A-Za-z0-9+.-]*://)[^/@\s]+@", r"\1", text)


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


def remotes(c, root):
    """{name: address it pushes to}, the address without a password."""
    _, out, _ = git(c, root, ["remote", "-v"])
    return {m[1]: scrub(m[2])[:300] for m in re.finditer(r"^(\S+)\t(.*) \(push\)", out, re.M)}


def push_target(c, root, b):
    """{remote, address, to: the branch there, new: not there yet} for the current branch, or None with nowhere to push."""
    rem = remotes(c, root) if b["branch"] else {}
    if not rem:
        return None
    if b["upstream"]:
        _, r, _ = git(c, root, ["config", "--get", f"branch.{b['branch']}.remote"])
        _, m, _ = git(c, root, ["config", "--get", f"branch.{b['branch']}.merge"])
        r, m = r.strip(), m.strip()
        if r in rem and m.startswith("refs/heads/"):
            return {"remote": r, "address": rem[r], "to": m[11:], "new": False}
        return None
    r = "origin" if "origin" in rem else next(iter(rem)) if len(rem) == 1 else ""
    return {"remote": r, "address": rem[r], "to": b["branch"], "new": True} if r else None


@router.get("")
def repo(path: str, c: Conn = Depends(conn_dep), panel_user: str = Depends(current_user)):
    """{repo: false}, or {repo, root, branch, head, upstream, ahead, behind, state, files, more, identity, sudo}."""
    root, gd = find_root(c, fs.clean(path))
    if not root:
        return {"repo": False}
    b, files = status(c, root)
    return {"repo": True, "root": root, **b, "push": push_target(c, root, b), "remotes": sorted(remotes(c, root)), "state": state_of(c, gd), "files": files[:MOST], "more": len(files) > MOST,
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


def remote_problem(err, no):
    """Why talking to the remote did not work, in plain words; no: "Not pulled", "Not pushed" ..."""
    low = err.lower()
    if "repository not found" in low or "does not appear to be a git repository" in low:
        return f"{no}: there is no such repository there, or this account's key may not open it. Check the address and who may see it."
    if "[rejected]" in low or "fetch first" in low or "non-fast-forward" in low:
        return f"{no}: the remote has commits this branch does not have. Pull first, then push again."
    if "[remote rejected]" in low or "protected branch" in low or "pre-receive hook declined" in low:
        return f"{no}: the remote refused it. " + _said("\n".join(x for x in err.splitlines() if "reject" in x.lower() or x.startswith("remote:") and x[7:].strip()), "")
    if "not possible to fast-forward" in low or "diverging" in low or "divergent" in low:
        return f"{no}: this branch and the remote both have new commits, so they need a merge or a rebase. Do that in the Terminal. No files were changed."
    if "would be overwritten" in low:
        return f"{no}: it would write over changes you have not committed. Commit or discard them first. " + _said(err, "")
    if "could not read username" in low or "could not read password" in low or "authentication failed" in low:
        return (f"{no}: the remote asks for a user name and password, and no one can type them here. Use an SSH address with a key "
                "(for GitHub, the GitHub… button sets one up), or store a token with git's credential helper in the Terminal.")
    if "host key verification failed" in low:
        return f"{no}: this account has not connected to that server before. Connect to it once with ssh in the Terminal and check its key. For GitHub, use Test the connection under GitHub…"
    if "permission denied (publickey" in low:
        return f"{no}: the remote did not accept this account's SSH key (or it has a passphrase). For GitHub, look under GitHub…; otherwise check the key in the Terminal."
    if "no tracking information" in low or "no such ref was fetched" in low:
        return f"{no}: this branch does not follow a branch of a remote."
    return f"{no}: " + _said(err, "Git did not say why")


def ready(c, path):
    """(root, branch dict, files) of a repository that is not in the middle of something."""
    root, gd = need_root(c, path)
    st = state_of(c, gd)
    if st:
        raise HTTPException(409, f"This repository is in the middle of {st}. Finish or abort it in the Terminal first.")
    return (root, *status(c, root))


@router.post("/fetch")
def fetch(body: PullBody, request: Request, c: Conn = Depends(conn_dep), panel_user: str = Depends(current_user)):
    """Looks at the remote for new commits; no file and no branch here changes."""
    root, _ = need_root(c, body.path)
    if not remotes(c, root):
        raise HTTPException(409, "This repository has no remote")
    code, out, err = git(c, root, ["fetch", "--quiet", "--no-recurse-submodules"], timeout=300, write=True)
    audit(panel_user, request.client.host, "fs_git_fetch", target=c.user, path=root, ok=(code == 0))
    if code != 0:
        raise HTTPException(400, remote_problem(err or out, "Not fetched"))
    b, _ = status(c, root)
    return {"ok": True, "ahead": b["ahead"], "behind": b["behind"], "upstream": b["upstream"]}


@router.post("/push")
def push(body: PullBody, request: Request, c: Conn = Depends(conn_dep), panel_user: str = Depends(current_user)):
    root, b, _ = ready(c, body.path)
    if not b["branch"] or not b["head"]:
        raise HTTPException(409, "There is no branch with commits to push here")
    t = push_target(c, root, b)
    if t is None:
        raise HTTPException(409, "There is no remote to push this branch to, or more than one to choose from. Push it once in the Terminal: git push -u REMOTE BRANCH")
    code, out, err = git(c, root, ["push", "--quiet", "--no-follow-tags"] + (["--set-upstream"] if t["new"] else [])
                         + ["--", t["remote"], f"refs/heads/{b['branch']}:refs/heads/{t['to']}"], timeout=300, write=True)
    audit(panel_user, request.client.host, "fs_git_push", target=c.user, path=root, remote=t["remote"], branch=t["to"], ok=(code == 0))
    if code != 0:
        raise HTTPException(400, remote_problem(err or out, "Not pushed"))
    return {"ok": True, "remote": t["remote"], "branch": t["to"], "commits": b["ahead"], "new": t["new"]}


def _branches(c, root):
    code, out, err = git(c, root, ["for-each-ref", "--sort=-committerdate", "--format=%(refname)%1f%(upstream:short)%1f%(committerdate:unix)%1f%(subject)%1f%(symref)",
                                   "refs/heads", "refs/remotes"])
    if code != 0:
        raise HTTPException(400, _said(err, "Git could not list the branches"))
    rows = []
    for ln in out.splitlines():
        f = ln.split("\x1f")
        if len(f) < 5 or f[-1]:                       # a symref: origin/HEAD, a second name for a branch
            continue
        local = f[0].startswith("refs/heads/")
        rows.append({"name": f[0].split("/", 2)[2], "remote": not local, "upstream": f[1], "when": int(f[2]) if f[2].isdigit() else 0,
                     "subject": "\x1f".join(f[3:-1])[:300]})
    return rows


@router.get("/branches")
def branches(path: str, c: Conn = Depends(conn_dep), panel_user: str = Depends(current_user)):
    """{branches: [{name, remote, upstream, when, subject}], more}: this repository's, then the remotes' that have no branch here."""
    root, _ = need_root(c, path)
    rows = _branches(c, root)
    here = {r["name"] for r in rows if not r["remote"]}
    rows = [r for r in rows if not r["remote"]] + [r for r in rows if r["remote"] and r["name"].split("/", 1)[-1] not in here]
    return {"branches": rows[:MOST], "more": len(rows) > MOST}


class SwitchBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    path: str
    branch: str = Field(min_length=1, max_length=200)
    create: bool = False


@router.post("/switch")
def switch(body: SwitchBody, request: Request, c: Conn = Depends(conn_dep), panel_user: str = Depends(current_user)):
    root, b, _ = ready(c, body.path)
    name = body.branch.strip()
    rows = {(r["name"], r["remote"]) for r in _branches(c, root)}
    if body.create:
        code, _, _ = git(c, root, ["check-ref-format", "refs/heads/" + name])
        if code != 0 or name.startswith("-") or name == "HEAD":
            raise HTTPException(400, "That is not a name for a branch: use letters, digits, - and /, without spaces")
        if (name, False) in rows:
            raise HTTPException(409, f"There is a branch {name} already")
        if not b["head"]:
            raise HTTPException(409, "Make the first commit before a new branch")
        args = ["--no-track", "-c", name]
    elif (name, False) in rows:
        args = [name]
    elif (name, True) in rows and "/" in name:       # a remote's: a branch here that follows it
        short = name.split("/", 1)[1]
        if (short, False) in rows:
            raise HTTPException(409, f"There is a branch {short} here already: switch to that one")
        args, name = ["-c", short, "--track", name], short
    else:
        raise HTTPException(404, "That branch is not there any more")
    code, out, err = git(c, root, ["switch", "--quiet", "--no-guess"] + args, timeout=300, write=True)
    audit(panel_user, request.client.host, "fs_git_switch", target=c.user, path=root, branch=name, create=body.create, ok=(code == 0))
    if code != 0:
        why = remote_problem(err or out, "Not switched")
        raise HTTPException(400, why)
    return {"ok": True, "branch": name}


class DiscardBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    path: str
    files: List[str] = Field(min_length=1, max_length=200)


@router.post("/discard")
def discard(body: DiscardBody, request: Request, c: Conn = Depends(conn_dep), panel_user: str = Depends(current_user)):
    """These files as in the last commit: {discarded, kept: in versions, binned: in the recycle bin, failed: [{path, why}]}."""
    import recyclebin
    root, b, files = ready(c, body.path)
    by = {f["path"]: f for f in files}
    chosen = [by[p] for p in dict.fromkeys(body.files) if p in by]
    if len(chosen) != len(set(body.files)):
        raise HTTPException(409, "Some of these files have no changes any more. Look again.")
    if any(f["what"] == "Conflict" for f in chosen):
        raise HTTPException(409, "A file with a conflict can't be discarded here. Resolve it in the Terminal.")
    full = lambda f: root.rstrip("/") + "/" + f["path"].rstrip("/")
    gone = [f for f in chosen if f["what"] == "Deleted"]
    new = [f for f in chosen if f not in gone and (f["x"] in "?ARC" or not b["head"])]      # not in the last commit under this name
    changed = [f for f in chosen if f not in gone and f not in new]
    failed, kept, binned = [], set(), set()
    if changed:
        kept = set(fs.keep_versions(c, [full(f) for f in changed]))
        failed += [{"path": f["path"], "why": "Its text now could not be kept, so it was left as it is"} for f in changed if full(f) not in kept]
    if new:
        d = recyclebin._run(c, ["put"] + fs.deletable(c, [full(f) for f in new]), True)
        binned = {x["path"] for x in d["moved"]}
        why = {x["path"]: x["why"] for x in d["failed"]}
        failed += [{"path": f["path"], "why": why.get(full(f), "It could not go to the recycle bin") + ", so it was left as it is"} for f in new if full(f) not in binned]
    back = [f for f in changed if full(f) in kept] + gone
    was_new = [f for f in new if full(f) in binned and f["x"] != "?"]
    paths = [f["path"] for f in back + was_new] + [f["orig"] for f in was_new if f["orig"] and f["x"] == "R"]
    if paths:
        cmd = ["restore", "--source=HEAD", "--staged", "--worktree", "--"] if b["head"] else ["rm", "--cached", "--quiet", "--ignore-unmatch", "--"]
        code, out, err = git(c, root, cmd + paths, timeout=300, write=True)
        if code != 0:
            audit(panel_user, request.client.host, "fs_git_discard", target=c.user, path=root, files=len(chosen), ok=False)
            raise HTTPException(400, "Not discarded: " + _said(err or out, "Git did not say why") + ". What was changed is kept in the files' versions and the recycle bin.")
    n = len(chosen) - len(failed)
    audit(panel_user, request.client.host, "fs_git_discard", target=c.user, path=root, files=n, failed=len(failed), ok=True)
    return {"discarded": n, "kept": len(kept), "binned": len(binned), "failed": failed}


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
        raise HTTPException(400, remote_problem(err or out, "Not pulled"))
    _, head, _ = git(c, root, ["rev-parse", "HEAD"])
    new, n = head.strip(), 0
    if new != b["head"] and b["head"]:
        _, k, _ = git(c, root, ["rev-list", "--count", f"{b['head']}..{new}"])
        n = int(k) if k.strip().isdigit() else 0
    return {"ok": True, "changed": new != b["head"], "commits": n, "id": new}
