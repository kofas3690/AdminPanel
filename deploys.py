"""7.9.126: Deploy on push, for a repository in the File manager's Git window.

GitHub can't call a panel on a private network, so the server looks at the remote every few minutes instead. The work is
done by deployer.py on the server, as the connected account, from that account's own crontab; the panel only sets it up and
shows it. It holds no password and has no root helper for this: what a push can start is what the account could do anyway.

Restarting a service is the one step that needs root. It takes sudo to be on in the File manager when it is chosen, and
adds one sudo rule, for this account and exactly `systemctl restart THAT.service`, checked by visudo before it is used.
Administrators only, as all of /api/fs."""
import base64, json, os, re
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field
import fs, gitrepo
from auth import current_user
from audit import audit
from fs import Conn, conn_dep

router = APIRouter(prefix="/api/fs/git/deploy")
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "deployer.py"), encoding="utf-8") as _f:
    SRC = _f.read()
SELF = base64.b64encode(SRC.encode()).decode()
SERVICE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9@._-]{0,120}\.service$")
ACCOUNT = re.compile(r"^[a-z_][a-z0-9_-]{0,31}$")


def ask(c, *args, timeout=60):
    code, out, err = fs.run(c, ["env", "HOME=" + c.home, "python3", "-I", "-c", SRC, *args], timeout=timeout, limit=2000000, plain=True)
    try:
        d = json.loads(out.strip().splitlines()[-1])
    except (ValueError, IndexError):
        raise HTTPException(400, "python3 is not installed on this server" if code == 127 else "It did not work: " + (err.strip().splitlines() or ["no reason given"])[-1][:300])
    if "error" in d:
        raise HTTPException(409, d["error"])
    return d


def rule_file(i):
    return "/etc/sudoers.d/adminpanel-deploy-" + i


def add_rule(c, i, service):
    """The sudo rule for restarting this service, as root through the File manager's sudo: systemctl's path."""
    if not ACCOUNT.match(c.user):
        raise HTTPException(400, "This account's name can't be put in a sudo rule safely")
    code, out, err = fs.run(c, ["/bin/sh", "-c", r'''p=$(command -v systemctl) || { echo "this server has no systemd" >&2; exit 1; }
"$p" cat -- "$2" >/dev/null 2>&1 || { echo "there is no service $2" >&2; exit 1; }
command -v visudo >/dev/null || { echo "visudo is missing" >&2; exit 1; }
umask 077; t=$(mktemp "$3.XXXXXX") || exit 1
printf '# Added by AdminPanel (deploy on push). Removing the deploy in the File manager removes it.\n%s ALL=(root) NOPASSWD: %s restart %s\n' "$1" "$p" "$2" > "$t"
if visudo -cqf "$t" >&2; then chmod 440 "$t" && mv -f "$t" "$3" && echo "$p"; else rm -f "$t"; exit 1; fi''', "sh", c.user, service, rule_file(i)], timeout=60)
    if code != 0 or not out.strip().startswith("/"):
        raise HTTPException(400, "The service can't be restarted by a deploy: " + (err.strip()[:300] or "the sudo rule was not accepted"))
    return out.strip()


def drop_rule(c, i):
    fs.run(c, ["rm", "-f", "--", rule_file(i)], timeout=60)


def need_sudo(c, what):
    if not fs.sudo_on(c) and c.user != "root":
        raise HTTPException(409, f"Turn on Use sudo in the File manager first: {what}")


@router.get("")
def get(path: str, c: Conn = Depends(conn_dep), panel_user: str = Depends(current_user)):
    root, _ = gitrepo.need_root(c, path)
    b, _ = gitrepo.status(c, root)
    d = ask(c, "get", root)
    return {**d, "branch": b["branch"], "upstream": b["upstream"], "sudo": fs.sudo_on(c) or c.user == "root", "account": c.user}


class DeployBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    path: str
    on: bool = True
    every: int = Field(default=5, ge=1, le=1440)     # minutes
    command: str = Field(default="", max_length=5000)
    service: str = Field(default="", max_length=130)
    minutes: int = Field(default=10, ge=1, le=120)   # the command's time limit


@router.post("")
def put(body: DeployBody, request: Request, c: Conn = Depends(conn_dep), panel_user: str = Depends(current_user)):
    root, _ = gitrepo.need_root(c, body.path)
    b, _ = gitrepo.status(c, root)
    now = ask(c, "get", root)
    old = now["deploy"] or {}
    if now["busy"]:
        raise HTTPException(409, "A run is going on. Wait until it has finished.")
    if not b["branch"] or not b["upstream"]:
        raise HTTPException(409, "This branch does not follow a branch of a remote, so there is nothing to look at. Push it first.")
    command = body.command.replace("\r\n", "\n").strip()
    if "\0" in command:
        raise HTTPException(400, "The command holds a character it can't")
    service = body.service.strip()
    if service and not service.endswith(".service"):
        service += ".service"
    if service and not SERVICE.match(service):
        raise HTTPException(400, "That is not the name of a service")
    if body.on:                                      # what stops a fetch now would stop every one after
        code, out, err = gitrepo.git(c, root, ["fetch", "--quiet", "--no-recurse-submodules"], timeout=300, write=True)
        if code != 0:
            raise HTTPException(400, gitrepo.remote_problem(err or out, "Not saved"))
    sc = old.get("systemctl", "")
    if service != old.get("service", ""):
        need_sudo(c, "restarting a service needs one sudo rule, and choosing another one changes it" if service else "it takes away the sudo rule for " + old["service"])
        if service:
            sc = add_rule(c, now["id"], service)
    cfg = {"root": root, "branch": b["branch"], "on": body.on, "every": body.every, "command": command, "service": service, "minutes": body.minutes,
           "systemctl": sc if service else ""}
    try:
        ask(c, "set", SELF, json.dumps(cfg))
    except HTTPException:
        if service and not old.get("service"):
            drop_rule(c, now["id"])
        raise
    if old.get("service") and not service:
        drop_rule(c, now["id"])
    audit(panel_user, request.client.host, "fs_git_deploy_set", target=c.user, path=root, branch=b["branch"], on=body.on, every=body.every,
          command=bool(command), service=service, ok=True)
    return {"ok": True}


class PathBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    path: str


@router.post("/remove")
def remove(body: PathBody, request: Request, c: Conn = Depends(conn_dep), panel_user: str = Depends(current_user)):
    root, _ = gitrepo.need_root(c, body.path)
    d = ask(c, "get", root)
    service = (d["deploy"] or {}).get("service", "")
    if service:
        need_sudo(c, f"removing this also takes away its sudo rule for {service}")
    ask(c, "remove", root)
    if service:
        drop_rule(c, d["id"])
    audit(panel_user, request.client.host, "fs_git_deploy_remove", target=c.user, path=root, ok=True)
    return {"ok": True}


class RunBody(PathBody):
    again: bool = False


@router.post("/run")
def run(body: RunBody, request: Request, c: Conn = Depends(conn_dep), panel_user: str = Depends(current_user)):
    """Look now; again: run the command and the restart even without new commits."""
    root, _ = gitrepo.need_root(c, body.path)
    ask(c, "start", SELF, root, "again" if body.again else "now")
    audit(panel_user, request.client.host, "fs_git_deploy_run", target=c.user, path=root, again=body.again, ok=True)
    return {"ok": True}


@router.get("/log")
def log(path: str, t: int, c: Conn = Depends(conn_dep), panel_user: str = Depends(current_user)):
    root, _ = gitrepo.need_root(c, path)
    return ask(c, "log", root, str(max(0, t)))
