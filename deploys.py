"""7.9.126: Deploy on push, for a repository in the File manager's Git window.

GitHub can't call a panel on a private network, so the server looks at the remote every few minutes instead. The work is
done by deployer.py on the server, as the connected account, from that account's own crontab; the panel only sets it up and
shows it. It holds no password and has no root helper for this: what a push can start is what the account could do anyway.

Restarting a service is the one step that needs root. It takes sudo to be on in the File manager when it is chosen, and
adds one sudo rule, for this account and exactly `systemctl restart THAT.service`, checked by visudo before it is used.
Administrators only, as all of /api/fs.

7.9.127: alerts. The panel can't read the account's files without a connection, but it can read the journal, where the
program writes each result. It believes a line only from the user id of the account whose deploy it is (the journal records
that itself), and only for a deploy this panel knows: one that was saved, or shown, here.

7.9.130: the Deploys page: every deploy this panel knows, from the journal alone; and all there is to see and do for those
of the accounts this browser session is connected as in the File manager."""
import base64, hashlib, json, os, re, subprocess, threading, time
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field
import fs, gitrepo
from auth import current_user
from audit import audit
from fs import Conn, conn_dep
from store import PersistentDict

router = APIRouter(prefix="/api/fs/git/deploy")
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "deployer.py"), encoding="utf-8") as _f:
    SRC = _f.read()
SELF = base64.b64encode(SRC.encode()).decode()
PROG = hashlib.sha256(SRC.encode()).hexdigest()
known = PersistentDict("deploys")                    # 7.9.127: id -> {root, account, uid, on, branch, run: {ok, step, why, to, t}, away: why or ""}
marks = PersistentDict("deploys_seen")               # "journal": the time read up to
JOURNALCTL = "/usr/bin/journalctl"
LINE = re.compile(r"^(.*) \[([0-9a-f]{16}) (ok|pull|command|service|undone|away|back) ([0-9a-f]{7,12}|-)\]$")
READ_EVERY = 45
_read = {"t": 0.0}
_read_lock = threading.Lock()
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


# ---------------- 7.9.127: alerts ----------------
def remember(c, d):
    """What the account's own files say of a deploy, for the alerts; one that is not there is forgotten."""
    cfg = d["deploy"]
    if not cfg:
        if d["id"] in dict(known.items()):
            del known[d["id"]]
        return
    r = (d["runs"] or [None])[0]
    b = (r or {}).get("back")
    known[d["id"]] = {"every": cfg["every"], "service": cfg["service"], "subject": r["subject"] if r else "",       # 7.9.130: for the Deploys page
                      "root": cfg["root"], "account": c.user, "uid": d["uid"], "on": bool(cfg.get("on")), "branch": cfg["branch"],
                      "run": {"ok": bool(r["ok"] or r.get("cleared")), "step": "undone" if b and b["ok"] else r["step"],
                              "why": r["why"] + (f" -- went back to {b['to'][:7]}" if b and b["ok"] else f" -- did not go back: {b['why']}" if b else ""), "to": r["to"][:12], "t": r["t"]} if r else None,
                      "away": (d["fetch"] or "no reason given") if d["away"] else ""}


def take(entries, rows):
    """Journal entries (json objects, oldest first) into the known deploys (changed in place); the ids that changed."""
    changed = set()
    for e in entries:
        msg = e.get("MESSAGE")
        m = LINE.match(msg) if isinstance(msg, str) else None
        k = rows.get(m[2]) if m else None
        if not k or str(e.get("_UID", "")) != str(k["uid"]):
            continue
        t, text = int(e.get("__REALTIME_TIMESTAMP", 0)) // 1000000, m[1].split(": ", 1)[-1]
        if m[3] == "away":
            k["away"] = text.split(": ", 1)[-1][:300] or "no reason given"
        elif m[3] == "back":
            k["away"] = ""
        elif not k["run"] or t >= k["run"]["t"]:
            if not k["run"] or m[4] != k["run"]["to"]:       # the journal has no subject: the page shows the commit until it is read again
                k["subject"] = ""
            ok = m[3] == "ok"
            k["run"] = {"ok": ok, "step": "" if ok else m[3], "why": "" if ok else text.removeprefix("failed: ")[:300], "to": "" if m[4] == "-" else m[4], "t": t}
        changed.add(m[2])
    return changed


def read_journal():
    rows = dict(known.items())
    if not rows:
        return rows
    with _read_lock:
        now = time.time()
        if now - _read["t"] < READ_EVERY:
            return dict(known.items())
        _read["t"] = now
        since = marks.get("journal") or now - 86400
        r = subprocess.run([JOURNALCTL, "-q", "--no-pager", "-o", "json", "--output-fields=MESSAGE,_UID", "-t", "adminpanel-deploy", "-n", "2000", f"--since=@{int(since) - 5}"],
                           capture_output=True, text=True, errors="replace", timeout=20, env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"}, stdin=subprocess.DEVNULL)
        if r.returncode != 0:
            return rows
        entries = []
        for ln in r.stdout.splitlines():
            try:
                entries.append(json.loads(ln))
            except ValueError:
                continue
        rows = dict(known.items())                   # as it is now: a deploy may have been removed meanwhile
        for i in take([e for e in entries if isinstance(e, dict)], rows):
            known[i] = rows[i]
        marks["journal"] = int(now)
    return rows


def alerts():
    """For alerts.py: each deploy that is on and whose last run failed, or whose remote can't be reached for an hour."""
    out = []
    for i, k in sorted(read_journal().items()):
        if not k["on"]:
            continue
        name = k["root"].rstrip("/").split("/")[-1] or "/"
        where = f" It is in {k['root']}, of the account {k['account']}. See the Deploys page."
        r = k["run"]
        if r and not r["ok"]:
            why, _, went = r["why"].partition(" -- ")         # 7.9.128: what became of going back
            why = why.rstrip(".") + (f". It {went.rstrip('.')}" if went else "")
            what = {"undone": "It runs as before. That commit is held until there is another one.",
                    "pull": "The new commits were not pulled, and it runs as before.", "service": "The new files are there and the command ran."}.get(
                r["step"], "The new files are there, but the command did not finish well. It is not tried again until there is another commit or you press Run again.")
            out.append({"id": "deploy:" + i, "severity": "warning", "kind": "deploy", "repo": name, "title": f"The deploy of {name} failed" + (", and was undone" if r["step"] == "undone" else ""),
                        "detail": f"{why}. {what}{where}", "link": "/deploys.html"})
        if k["away"]:
            out.append({"id": "deploy-away:" + i, "severity": "warning", "kind": "deploy", "repo": name, "title": f"{name} can't look for new commits",
                        "detail": f"The remote could not be reached for an hour or more, so nothing new is deployed: {k['away'].rstrip('.')}.{where}", "link": "/deploys.html"})
    return out


@router.get("")
def get(path: str, c: Conn = Depends(conn_dep), panel_user: str = Depends(current_user)):
    root, _ = gitrepo.need_root(c, path)
    b, _ = gitrepo.status(c, root)
    d = ask(c, "get", root)
    remember(c, d)
    if d["deploy"] and d["prog"] != PROG:            # 7.9.127: set up by an earlier version: its program as it is now
        ask(c, "refresh", SELF)
    return {**d, "branch": b["branch"], "upstream": b["upstream"], "head": b["head"], "sudo": fs.sudo_on(c) or c.user == "root", "account": c.user}


class DeployBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    path: str
    on: bool = True
    every: int = Field(default=5, ge=1, le=1440)     # minutes
    command: str = Field(default="", max_length=5000)
    service: str = Field(default="", max_length=130)
    minutes: int = Field(default=10, ge=1, le=120)   # the command's time limit
    undo: bool = False                               # 7.9.128: go back when the command or the restart fails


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
    cfg = {"root": root, "branch": b["branch"], "on": body.on, "every": body.every, "command": command, "service": service, "minutes": body.minutes, "undo": body.undo,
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
    remember(c, ask(c, "get", root))
    return {"ok": True}


class PathBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    path: str


@router.post("/remove")
def remove(body: PathBody, request: Request, c: Conn = Depends(conn_dep), panel_user: str = Depends(current_user)):
    path = fs.clean(body.path)
    if any(x["root"] == path for x in ask(c, "gone")["gone"]):       # 7.9.127: its folder is gone, so there is no repository to ask
        root = path
    else:
        root, _ = gitrepo.need_root(c, path)
    d = ask(c, "get", root)
    service = (d["deploy"] or {}).get("service", "")
    if service:
        need_sudo(c, f"removing this also takes away its sudo rule for {service}")
    ask(c, "remove", root)
    if service:
        drop_rule(c, d["id"])
    if d["id"] in dict(known.items()):
        del known[d["id"]]
    audit(panel_user, request.client.host, "fs_git_deploy_remove", target=c.user, path=root, ok=True)
    return {"ok": True}


class RunBody(PathBody):
    again: bool = False
    back: str = Field(default="", pattern=r"^([0-9a-f]{40}|[0-9a-f]{64})?$")     # 7.9.128: the commit to go back to
    release: bool = False                                                       # the held commit after all


@router.post("/run")
def run(body: RunBody, request: Request, c: Conn = Depends(conn_dep), panel_user: str = Depends(current_user)):
    """Look now; again: run the command and the restart even without new commits; back: go back to an earlier commit;
    release: pull the commit that is held."""
    root, _ = gitrepo.need_root(c, body.path)
    if body.again + bool(body.back) + body.release > 1:
        raise HTTPException(400, "One of these at a time")
    ask(c, "start", SELF, root, *(["back", body.back] if body.back else ["again" if body.again else "release" if body.release else "now"]))
    audit(panel_user, request.client.host, "fs_git_deploy_run", target=c.user, path=root, again=body.again, back=body.back[:12], release=body.release, ok=True)
    return {"ok": True}


@router.get("/gone")
def gone(c: Conn = Depends(conn_dep), panel_user: str = Depends(current_user)):
    """7.9.127: this account's deploys whose folder is not there any more: {gone: [{root, service}]}."""
    return ask(c, "gone")


# ---------------- 7.9.130: the Deploys page ----------------
@router.get("/all")
def every_one(request: Request, panel_user: str = Depends(current_user)):
    """{accounts: [{user, sudo, error}], deploys: [{id, root, account, on, branch, every, service, run, away, live}]}: every
    deploy known here; live, for an account connected in this session, is what the Deploy tab gets, with `there` and `head`.
    Looking does not count as using a connection, so a page left open does not keep one."""
    accounts, live = [], {}
    for a in fs.accounts(request, panel_user):
        with fs.plock:
            c = fs.pool.get((fs.token_of(request), a["user"]))
        if c is None:
            continue
        last, why = c.last, ""
        try:
            got = ask(c, "all")
            for d in got["deploys"]:
                remember(c, d)
                live[d["id"]] = d
            if got["deploys"] and got["deploys"][0]["prog"] != PROG:
                ask(c, "refresh", SELF)
            for i, k in list(known.items()):          # removed without this panel
                if k["uid"] == got["uid"] and i not in live:
                    del known[i]
        except HTTPException as e:
            why = str(e.detail)
        c.last = last
        accounts.append({"user": a["user"], "sudo": a["sudo"], "error": why})
    try:
        rows = read_journal()
    except (OSError, subprocess.SubprocessError):
        rows = dict(known.items())
    out = [{"id": i, "root": k["root"], "account": k["account"], "on": k["on"], "branch": k["branch"], "every": k.get("every", 0), "service": k.get("service", ""),
            "run": k["run"], "subject": k.get("subject", ""), "away": k["away"], "live": live.get(i)} for i, k in rows.items()]
    out.sort(key=lambda x: (x["root"].rstrip("/").split("/")[-1].lower(), x["root"], x["account"]))
    return {"accounts": accounts, "deploys": out}


class SwitchBody(PathBody):
    on: bool


@router.post("/switch")
def switch(body: SwitchBody, request: Request, c: Conn = Depends(conn_dep), panel_user: str = Depends(current_user)):
    """On or off, with the other settings as they are."""
    root = fs.clean(body.path)
    d = ask(c, "get", root)
    cfg = d["deploy"]
    if not cfg:
        raise HTTPException(404, "There is no deploy here")
    if body.on:                                      # as Save does it: the branch and the remote are looked at first
        b, _ = gitrepo.status(c, gitrepo.need_root(c, root)[0])
        if b["branch"] != cfg["branch"]:
            raise HTTPException(409, f"It is for {cfg['branch']}, but {b['branch'] or 'no branch'} is checked out. Open its settings to change that.")
        return put(DeployBody(path=root, on=True, every=cfg["every"], command=cfg["command"], service=cfg["service"], minutes=cfg["minutes"],
                              undo=bool(cfg.get("undo"))), request, c, panel_user)
    ask(c, "set", SELF, json.dumps({**cfg, "on": False}))
    audit(panel_user, request.client.host, "fs_git_deploy_set", target=c.user, path=root, on=False, ok=True)
    remember(c, ask(c, "get", root))
    return {"ok": True}


@router.get("/log")
def log(path: str, t: int, c: Conn = Depends(conn_dep), panel_user: str = Depends(current_user)):
    root, _ = gitrepo.need_root(c, path)
    return ask(c, "log", root, str(max(0, t)))
