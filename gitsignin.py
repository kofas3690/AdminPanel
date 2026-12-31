"""7.9.125: Git's sign-in to GitHub in the File manager, and cloning a repository.

Signing in is with an SSH key of the connected account, because no one can type a password here:
- The key is the first one ssh itself would use for github.com that has no passphrase. Without one, the panel makes an
  ed25519 key. It never replaces or changes a key that is there: when id_ed25519 is taken (by one with a passphrase), the new
  one is id_ed25519_github, and ~/.ssh/config gets a block for github.com that names it and the ones used before.
- Only the public half is ever read or shown; the private half never leaves the server. The person adds it on GitHub.
- GitHub's own host key, as GitHub publishes it, goes into known_hosts when there is none for github.com yet, so the first
  connection is checked too. One that is there is never changed: a different key is refused and said.
- A repository whose remote is a https://github.com address can be changed to the SSH one.
Clone makes a new folder and never writes over anything; https and ssh addresses only, without a password in them.

All of it runs as the connected account, never through sudo, even while sudo is on. Administrators only, as all of /api/fs."""
import posixpath, re, shlex
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field
import fs, gitrepo
from auth import current_user
from audit import audit
from fs import Conn, conn_dep

router = APIRouter(prefix="/api/fs/git")
HOST = "github.com"
# https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/githubs-ssh-key-fingerprints
# SHA256:+DiY3wvvV6TuJJhbpZisF/zLDA0zPMSvHdkr4UvCOqU
HOST_KEY = "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIOMqqnkVzrm0SdG6UOoqKLsabgH5C9okWi0dh2l9GKJl"
HTTPS_RE = re.compile(r"^https?://(?:[^/@\s]+@)?(?:www\.)?github\.com/([A-Za-z0-9][A-Za-z0-9-]*)/([A-Za-z0-9._-]+?)(?:\.git)?/?$", re.I)
CLONE_HTTPS = re.compile(r"^https://([A-Za-z0-9][A-Za-z0-9.-]*|\[[0-9A-Fa-f:]+\])(:\d{1,5})?/[^\s\x00-\x1f\x7f]+$")
CLONE_SSH = re.compile(r"^ssh://([A-Za-z0-9_][A-Za-z0-9._-]*@)?([A-Za-z0-9][A-Za-z0-9.-]*|\[[0-9A-Fa-f:]+\])(:\d{1,5})?/[^\s\x00-\x1f\x7f]+$")
CLONE_SCP = re.compile(r"^([A-Za-z0-9_][A-Za-z0-9._-]*@)([A-Za-z0-9][A-Za-z0-9.-]*):(?!-)[^\s\x00-\x1f\x7f]+$")


def sh(c, script, *args, timeout=60):
    """A /bin/sh script as the account; $1 is its home."""
    return fs.run(c, ["env", "LC_ALL=C", "/bin/sh", "-c", script, "sh", c.home, *args], timeout=timeout, plain=True)


# The key files ssh would try for GitHub, in its order: "ok FILE PUBLIC" (no passphrase) or "locked FILE".
KEYS = r'''command -v ssh >/dev/null && command -v ssh-keygen >/dev/null || exit 127
ssh -G git@github.com 2>/dev/null </dev/null | sed -n 's/^identityfile //p' | while IFS= read -r f; do
  case "$f" in "~/"*) f="$1/${f#??}";; esac
  [ -f "$f" ] || continue
  if p=$(ssh-keygen -y -P "" -f "$f" 2>/dev/null </dev/null); then printf 'ok\t%s\t%s\n' "$f" "$p"; else printf 'locked\t%s\n' "$f"; fi
done'''


def keys(c):
    """(the key used: {file, public} or None, [files with a passphrase])"""
    code, out, _ = sh(c, KEYS)
    if code == 127:
        raise HTTPException(400, "The SSH client is not installed on this server. Install it in the Terminal: sudo apt install openssh-client (Fedora: sudo dnf install openssh-clients)")
    use, locked = None, []
    for ln in out.splitlines():
        f = ln.split("\t")
        if f[0] == "ok" and len(f) == 3 and use is None:
            use = {"file": f[1], "public": f[2]}
        elif f[0] == "locked" and len(f) == 2:
            locked.append(f[1])
    if use:
        words = use["public"].split()
        _, name, _ = sh(c, 'ssh-keygen -lf "$2" 2>/dev/null </dev/null; hostname', use["file"])
        lines = name.split("\n")
        m = re.match(r"\d+ (SHA256:\S+)", name)
        use["fingerprint"] = m[1] if m else ""
        host = re.sub(r"[^A-Za-z0-9.-]", "", (lines[-2] if len(lines) > 1 else ""))[:60]
        use["public"] = " ".join(words[:2]) + f" {c.user}@{host or 'server'}"
    return use, locked


def trust(c):
    """GitHub's published host key in known_hosts, when it has none for github.com."""
    code, _, err = sh(c, r'''umask 077; d="$1/.ssh"; mkdir -p "$d" || exit 1; k="$d/known_hosts"
ssh-keygen -F github.com -f "$k" >/dev/null 2>&1 && exit 0
[ ! -s "$k" ] || [ -z "$(tail -c 1 "$k")" ] || echo >> "$k" || exit 1
printf '%s\n' "$2" >> "$k"''', f"{HOST} {HOST_KEY}")
    if code != 0:
        raise HTTPException(400, "GitHub's key could not be added to known_hosts: " + (err.strip()[:200] or "no reason given"))


@router.get("/signin")
def signin(path: str = "", c: Conn = Depends(conn_dep), panel_user: str = Depends(current_user)):
    """{account, key: {file, public, fingerprint} or null, locked: [file], remotes: [{name, address, ssh}]}; remotes: this
    repository's that are https://github.com addresses."""
    use, locked = keys(c)
    rem = []
    if path:
        root, _ = gitrepo.find_root(c, fs.clean(path))
        for name, addr in (gitrepo.remotes(c, root) if root else {}).items():
            m = HTTPS_RE.match(addr)
            if m:
                rem.append({"name": name, "address": addr, "ssh": f"git@{HOST}:{m[1]}/{m[2]}.git"})
    return {"account": c.user, "key": use, "locked": locked, "remotes": rem}


@router.post("/signin/key")
def make_key(request: Request, c: Conn = Depends(conn_dep), panel_user: str = Depends(current_user)):
    use, locked = keys(c)
    if use:
        raise HTTPException(409, f"There is a key already: {use['file']}")
    code, out, err = sh(c, r'''umask 077; d="$1/.ssh"; mkdir -p "$d" && chmod 700 "$d" || exit 1
for n in id_ed25519 id_ed25519_github; do f="$d/$n"; if [ ! -e "$f" ] && [ ! -L "$f" ] && [ ! -e "$f.pub" ] && [ ! -L "$f.pub" ]; then break; fi; f=""; done
[ -n "$f" ] || { echo "$d/id_ed25519_github is there already, but it can not be used" >&2; exit 1; }
ssh-keygen -q -t ed25519 -N "" -C "$2@$(hostname)" -f "$f" </dev/null >&2 || exit 1
echo "$f"''', c.user)
    made = out.strip()
    if code == 0 and made:
        use, _ = keys(c)
        if not use:                                  # ssh would not try it for github.com: say so in its settings
            block = "\n# Added by AdminPanel: the key for GitHub\nHost github.com\n" + "".join(
                f'    IdentityFile "{f}"\n' for f in [made] + locked if '"' not in f and "\n" not in f)
            code, _, err = sh(c, 'umask 077; printf "%s" "$2" >> "$1/.ssh/config"', block)
            use, _ = keys(c)
    audit(panel_user, request.client.host, "fs_git_key", target=c.user, path=made, ok=bool(code == 0 and use))
    if code != 0 or not use:
        raise HTTPException(400, "No key was made: " + (err.strip()[:300] or "ssh does not use the new one for github.com; look at ~/.ssh/config")
                            if not made else f"The key {made} was made, but ssh does not use it for github.com. Look at ~/.ssh/config.")
    return {"ok": True, "key": use}


def test_answer(code, text):
    """What `ssh -T git@github.com` said -> {ok, name, repo, why}; repo: a deploy key, for that repository only."""
    m = re.search(r"^Hi ([^\s!]+)! You've successfully authenticated", text, re.M)
    if m:
        return {"ok": True, "name": m[1], "repo": "/" in m[1], "why": ""}
    low = text.lower()
    if "identification has changed" in low or "host key verification failed" in low:
        why = ("The server that answered does not have the key kept for github.com in this account's known_hosts, so nothing was sent. "
               "Either that entry is old, or something is between this server and GitHub. Check it in the Terminal before removing it: ssh-keygen -R github.com")
    elif "permission denied" in low:
        why = "GitHub answered, but does not know this key yet. Add the public key on GitHub, then test again."
    elif "could not resolve" in low or "name or service" in low:
        why = "This server could not find github.com. Check its internet connection and DNS."
    elif code == 124 or "timed out" in low or "refused" in low or "unreachable" in low or "no route" in low:
        why = "This server could not reach GitHub on port 22. A firewall may block it; an https address does not need that port."
    else:
        why = "GitHub did not accept the connection: " + ("; ".join(x.strip() for x in text.splitlines() if x.strip())[:300] or "no reason given")
    return {"ok": False, "name": "", "repo": False, "why": why}


@router.post("/signin/test")
def test(request: Request, c: Conn = Depends(conn_dep), panel_user: str = Depends(current_user)):
    use, _ = keys(c)
    if not use:
        raise HTTPException(409, "Make a key first")
    trust(c)
    code, out, err = sh(c, "timeout 40 ssh -T -o BatchMode=yes -o ConnectTimeout=15 -o StrictHostKeyChecking=yes git@github.com </dev/null")
    d = test_answer(code, out + "\n" + err)
    audit(panel_user, request.client.host, "fs_git_signin_test", target=c.user, name=d["name"], ok=d["ok"])
    return d


class RemoteBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    path: str
    remote: str = Field(min_length=1, max_length=200)


@router.post("/signin/remote")
def to_ssh(body: RemoteBody, request: Request, c: Conn = Depends(conn_dep), panel_user: str = Depends(current_user)):
    """This remote's https://github.com address as the SSH one."""
    root, _ = gitrepo.need_root(c, body.path)
    if body.remote not in gitrepo.remotes(c, root):
        raise HTTPException(404, "That remote is not there any more")
    get = lambda k: [x for x in gitrepo.git(c, root, ["config", "--local", "--get-all", f"remote.{body.remote}.{k}"])[1].splitlines() if x]
    urls, push = get("url"), get("pushurl")
    m = HTTPS_RE.match(urls[0]) if len(urls) == 1 and not push else None
    if not m:
        raise HTTPException(409, "This remote has more than one address, or not a plain https://github.com one. Change it in the Terminal: git remote set-url")
    new = f"git@{HOST}:{m[1]}/{m[2]}.git"
    code, out, err = gitrepo.git(c, root, ["remote", "set-url", "--", body.remote, new], write=True)
    audit(panel_user, request.client.host, "fs_git_remote", target=c.user, path=root, remote=body.remote, address=new, ok=(code == 0))
    if code != 0:
        raise HTTPException(400, gitrepo._said(err or out, "Git did not change it"))
    return {"ok": True, "address": new}


class CloneBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    dir: str
    address: str = Field(min_length=1, max_length=1000)
    name: str = Field(default="", max_length=200)


def clone_address(text):
    """(address, the folder name git would give it), or a 400."""
    a = text.strip()
    if re.match(r"^[A-Za-z][A-Za-z0-9+.-]*://[^/]*:[^/]*@", a) or re.match(r"^https?://[^/]*@", a, re.I):
        raise HTTPException(400, "Leave the name and password out of the address: it would be kept in the repository's settings")
    if not (CLONE_HTTPS.match(a) or CLONE_SSH.match(a) or CLONE_SCP.match(a)):
        raise HTTPException(400, "Give an address like https://github.com/OWNER/NAME or git@github.com:OWNER/NAME.git")
    last = re.split(r"[/:]", a.rstrip("/"))[-1]
    return a, re.sub(r"\.git$", "", last)


@router.post("/clone")
def clone(body: CloneBody, request: Request, c: Conn = Depends(conn_dep), panel_user: str = Depends(current_user)):
    """The repository into a new folder of dir: {path}. Nothing is written over, and a clone that fails leaves nothing."""
    where = fs.clean(body.dir)
    addr, name = clone_address(body.address)
    name = body.name.strip() or name
    if name in ("", ".", "..") or "/" in name or re.search(r"[\x00-\x1f\x7f]", name):
        raise HTTPException(400, "That is not a name for a folder")
    dest = posixpath.join(where, name)
    code, _, _ = sh(c, '[ -e "$2" ] || [ -L "$2" ]', dest)
    if code == 0:
        raise HTTPException(409, f"There is something called {name} here already. Give the new folder another name.")
    if re.match(r"^(ssh://)?([^/@]+@)?github\.com[:/]", addr, re.I):
        trust(c)
    argv = ["env", "LC_ALL=C.UTF-8", "LANGUAGE=C", "GIT_TERMINAL_PROMPT=0", "GIT_ALLOW_PROTOCOL=https:ssh", "timeout", "800", "git",
            "-C", where, "clone", "--quiet", "--no-recurse-submodules", "--", addr, name]
    code, out, err = fs.run(c, argv, timeout=830, plain=True)
    audit(panel_user, request.client.host, "fs_git_clone", target=c.user, path=dest, address=gitrepo.scrub(addr), ok=(code == 0))
    if code == 127:
        raise HTTPException(400, "Git is not installed on this server. Install it in the Terminal: sudo apt install git (Fedora: sudo dnf install git)")
    if code == 124:
        raise HTTPException(504, "Not cloned: it took longer than 13 minutes, so it was stopped. Clone a repository this large in the Terminal: git clone "
                            + shlex.quote(addr))
    if code != 0:
        raise HTTPException(400, gitrepo.remote_problem(err or out, "Not cloned"))
    return {"ok": True, "path": dest}
