"""7.9.126: deploy on push, against a real SSH server, the real git, cron, sudo and a real remote (a bare repository here).

The account's own cron pulls and runs the command, without the panel; nothing runs as root but the one restart, through a
sudo rule for exactly that; a command that fails or hangs is recorded and not tried over and over; what is in the way of a
pull is said once; other crontab lines are kept; and removing it leaves nothing. systemctl is a stand-in (there is no
systemd in a test machine). The real part runs only as root with ADMINPANEL_SUDO_TEST=1; the quick checks always."""
import os, pwd, shutil, socket, subprocess, sys, tempfile, time
os.environ.setdefault("ADMINPANEL_DATA", tempfile.mkdtemp())
sys.path.insert(0, os.getcwd())
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)

import json
import gitrepo, deploys, alerts, mobileevents
js, html = open("static/page/files.js").read(), open("static/files.html").read()
check('post("git/deploy"' in js and 'post("git/deploy/run"' in js and 'post("git/deploy/remove"' in js and 'id="gtabd"' in html, "the page has it")
check(" deployer deploys " in open("packaging/build.sh").read() and "cron | cron-daemon" in open("packaging/build.sh").read() and "cronie" in open("packaging/rpm/build-rpm.sh").read(), "packaged, with cron")
for a, want in (("myapp.service", 1), ("a@b.service", 1), ("x", 0), ("-x.service", 0), ("a b.service", 0), ("a,b.service", 0), ("a.service, ALL", 0), ("*.service", 0), ("a.service\n", 0)):
    check(bool(deploys.SERVICE.fullmatch(a)) == bool(want), f"a service: {a!r}")
# 7.9.127: the journal's lines, and the alerts they make
ID = "0123456789abcdef"
def known(**k):
    deploys.known[ID] = {"root": "/home/ama/my app", "account": "ama", "uid": 1001, "on": True, "branch": "main", "run": None, "away": "", **k}
def says(msg, t, uid="1001", i=ID):
    return {"MESSAGE": msg.replace("ID", i), "_UID": uid, "__REALTIME_TIMESTAMP": str(t * 1000000)}
def after(*entries):
    rows = dict(deploys.known.items())
    deploys.take(list(entries), rows)
    return rows[ID]
known()
fail = says("/home/ama/my app: failed: The command ended with status 7 [ID command 4f1c9a2b3c4d]", 100)
check(after(fail)["run"] == {"ok": False, "step": "command", "why": "The command ended with status 7", "to": "4f1c9a2b3c4d", "t": 100}, "a failure read from the journal")
check(after(fail, says("/home/ama/my app: deployed 4f1c9a2 [ID ok 4f1c9a2b3c4d]", 200))["run"]["ok"], "a later one that worked")
check(after({**fail, "_UID": "1002"})["run"] is None and after({k: v for k, v in fail.items() if k != "_UID"})["run"] is None, "written by another account: not believed")
check(deploys.take([says("x: failed: y [ID command -]", 1, i="f" * 16), says("no shape", 1), {"MESSAGE": [1, 2]}, {}], dict(deploys.known.items())) == set(), "unknown deploys and other lines: left out")
a = after(says("/home/ama/my app: the remote can't be reached: ssh: no route [ID away -]", 5))
check(a["away"] == "ssh: no route" and after(says("r: the remote can't be reached: x [ID away -]", 5), says("r: the remote can be reached again [ID back -]", 6))["away"] == "", "away, and back")
deploys.read_journal, was_read = (lambda: dict(deploys.known.items())), deploys.read_journal
known(run={"ok": False, "step": "command", "why": "The command ended with status 7", "to": "4f1c9a2b3c4d", "t": 100}, away="no route")
al = alerts.deploy_alerts({})
check([x["id"] for x in al] == ["deploy:" + ID, "deploy-away:" + ID] and al[0]["title"] == "The deploy of my app failed" and "status 7. The new files are there" in al[0]["detail"] and "account ama" in al[0]["detail"] and al[0]["severity"] == "warning", f"the alerts: {al}")
check([mobileevents.classify(x)[:3] for x in al] == [("deploy_failed", "host", "my app"), ("deploy_remote_away", "host", "my app")] and "`deploy_failed`" in open("docs/mobile-api-v1.md").read(), "on the phone too")
check(any(x["id"] == "deploy:" + ID for x in alerts.scan()[1]), "on the Alerts page")
known(run={"ok": False, "step": "undone", "why": "The command ended with status 7 -- went back to 1111111", "to": "4f1c9a2b3c4d", "t": 100})
al = alerts.deploy_alerts({})
check(al[0]["title"] == "The deploy of my app failed, and was undone" and "status 7. It went back to 1111111. It runs as before." in al[0]["detail"], f"undone: {al}")
known(on=False, run={"ok": False, "step": "command", "why": "x", "to": "", "t": 1})
check(alerts.deploy_alerts({}) == [], "none while it is off")
del deploys.known[ID]
deploys.read_journal = was_read
check('U("git/deploy/gone")' in js and 'id="gdgone"' in html, "the page lists deploys whose folder is gone")

# 7.9.130: the Deploys page
pj, ph, shell = open("static/page/deploys.js").read(), open("static/deploys.html").read(), open("static/shell.js").read()
check('["Deploys", "/deploys.html"' in shell and '"/files.html", "/deploys.html"].includes' in shell and "/page/deploys.js" in ph, "the page, in the menu, for administrators")
check(all(x in pj for x in ('"/run"', '"/switch"', '"/remove"', '"/log"', "git/deploy/all")) and 'want.get("path")' in js, "its buttons; Settings opens the repository's Deploy tab")
check(al[0]["link"] == "/deploys.html", "the alerts lead there")

check("/usr/sbin/nologin" not in deploys.SRC and "sudo" in deploys.SRC and deploys.SRC.count('"sudo"') == 1, "sudo in one place only")

SSHD = shutil.which("sshd") or next((p for p in ("/usr/sbin/sshd", "/usr/bin/sshd") if os.path.exists(p)), "")
if os.getuid() != 0 or os.environ.get("ADMINPANEL_SUDO_TEST") != "1" or not SSHD or not shutil.which("sudo") or not shutil.which("useradd") or not shutil.which("git") or not shutil.which("cron") or os.path.exists("/usr/local/sbin/systemctl"):
    print("SKIP: needs root, sshd, sudo and ADMINPANEL_SUDO_TEST=1 (it adds accounts; run it in a throwaway machine)")
    raise SystemExit(0)

import paramiko
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient
import fs

U1, U2, U3 = "apsudo1", "apsudo2", "apsudo3"
PW = {U1: "Right!pass-1 'x\"", U2: "Other!pass-2", U3: "Nopw!pass-3"}
SUDOERS = "/etc/sudoers.d/zz-apsudo-test"
W = tempfile.mkdtemp(prefix="ap-sudo-")
os.chmod(W, 0o755)
logged = []

def cleanup():
    for u in (U1, U2, U3):
        subprocess.run(["pkill", "-KILL", "-u", u], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(0.2)
        subprocess.run(["userdel", "-f", "-r", u], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if os.path.exists(SUDOERS):
        os.remove(SUDOERS)
    subprocess.run(["/bin/sh", "-c", "rm -rf /srv/ap-git-* /etc/sudoers.d/adminpanel-deploy-* /usr/local/sbin/systemctl /var/spool/cron/crontabs/apsudo1"])

cleanup()
try:
    for u in (U1, U2, U3):
        subprocess.run(["useradd", "-m", "-s", "/bin/bash", u], check=True)
        subprocess.run(["chpasswd"], input=f"{u}:{PW[u]}\n", text=True, check=True)
    subprocess.run(["usermod", "-aG", "sudo", U1], check=True)
    with open(SUDOERS, "w") as f:
        f.write(f"{U3} ALL=(ALL) NOPASSWD: ALL\n")
    os.chmod(SUDOERS, 0o440)

    subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", f"{W}/host"], check=True)
    with socket.socket() as so:
        so.bind(("127.0.0.1", 0))
        PORT = so.getsockname()[1]
    with open(f"{W}/sshd_config", "w") as f:
        f.write(f"Port {PORT}\nListenAddress 127.0.0.1\nHostKey {W}/host\nPidFile {W}/pid\nUsePAM no\nPasswordAuthentication yes\n"
                f"KbdInteractiveAuthentication no\nPermitRootLogin no\nSubsystem sftp internal-sftp\nLogLevel ERROR\n")
    os.makedirs("/run/sshd", exist_ok=True)
    sshd = subprocess.Popen([SSHD, "-D", "-e", "-f", f"{W}/sshd_config"], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
    for _ in range(50):
        try:
            socket.create_connection(("127.0.0.1", PORT), 0.2).close()
            break
        except OSError:
            time.sleep(0.1)

    app = FastAPI()
    app.include_router(fs.router)
    app.include_router(gitrepo.router)
    app.include_router(deploys.router)
    deploys.audit = gitrepo.audit = lambda *a, **k: logged.append((a, k))
    app.dependency_overrides[fs.current_user] = lambda: "boss"
    CONN = {}
    def fake_conn(request: Request, user: str):
        return CONN["c"]
    app.dependency_overrides[fs.conn_dep] = fake_conn
    fs.audit = lambda *a, **k: logged.append((a, k))
    fs.sessions = {"tok": {"user": "boss"}}           # the reaper keeps connections of a live panel session only
    cl = TestClient(app, cookies={"session": "tok"})

    def connect(u):
        cli = paramiko.SSHClient()
        cli.set_missing_host_key_policy(paramiko.AutoAddPolicy())  # nosec B507: a test's own sshd on 127.0.0.1
        cli.connect("127.0.0.1", port=PORT, username=u, password=PW[u], look_for_keys=False, allow_agent=False, timeout=10)
        CONN["c"] = fs.Conn(cli, u, f"/home/{u}", "tok")
        fs.pool[("tok", u)] = CONN["c"]
        return CONN["c"]

    c1 = connect(U1)
    Q = {"user": U1}
    HOME = f"/home/{U1}"
    R = f"{HOME}/site"
    def g(*a, cwd=R, u=U1):
        r = subprocess.run(["runuser", "-u", u, "--", "env", "-i", "PATH=/usr/bin:/bin", f"HOME=/home/{u}", "GIT_CONFIG_NOSYSTEM=1", "git", "-C", cwd, "-c", "commit.gpgsign=false", "-c", "user.name=Ama", "-c", "user.email=ama@example.com", *a], capture_output=True, text=True)
        if r.returncode:
            print("     git", a, r.stderr.strip()[:200])
        return r.stdout
    def get(op="", **k):
        r = cl.get("/api/fs/git" + ("/" + op if op else ""), params={**Q, "path": R, **k})
        return r.status_code, r.json()
    def do(op, **k):
        r = cl.post("/api/fs/git/" + op, params=Q, json={"path": R, **k})
        return r.status_code, r.json()
    def put(rel, text, root=R):
        p = f"{root}/{rel}"
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, "w").write(text)
        subprocess.run(["chown", "-R", f"{U1}:{U1}", root], check=True)
    os.makedirs(R); shutil.chown(R, U1, U1)

    CRON = None
    REST = "/srv/ap-git-restarts"
    open("/usr/local/sbin/systemctl", "w").write(f"""#!/bin/sh
case "$1" in
  cat) [ "$3" = web.service ] || [ "$3" = down.service ];;
  restart) echo "$(id -un) $2" >> {REST};;
  is-active) [ "$2" = web.service ] && echo active || {{ echo failed; exit 3; }};;
  *) exit 1;;
esac
""")
    os.chmod("/usr/local/sbin/systemctl", 0o755)
    restarts = lambda: open(REST).read().splitlines() if os.path.exists(REST) else []
    REM, OT, B = f"{HOME}/remote.git", f"{HOME}/other", f"{HOME}/.local/share/adminpanel-deploy"
    def push(rel, text):
        put(rel, text, OT); g("add", "-A", cwd=OT); g("commit", "-qm", f"{rel}: {text.strip()[:40]}", cwd=OT); g("push", "-q", cwd=OT)
        return g("rev-parse", "HEAD", cwd=OT).strip()
    def dep():
        return get("deploy")[1]
    def save(**k):
        return do("deploy", **{"every": 1, "command": "", "service": "", "minutes": 1, **k})
    def ran(n, wait=30):
        for _ in range(wait * 5):
            d = dep()
            if not d["busy"] and len(d["runs"]) >= n:
                break
            time.sleep(0.2)
        return d
    def look(wait=30, **how):
        """Look now, until it has finished."""
        before = dep()["checked"]
        time.sleep(1.05)
        code, j = do("deploy/run", **how)
        if code != 200:
            return code, j
        for _ in range(wait * 5):
            d = dep()
            if d["checked"] > before and not d["busy"]:
                return code, d
            time.sleep(0.2)
        return 0, d
    # stand-ins for the journal: logger writes what journald would record, with the real user id
    J = "/srv/ap-git-journal"
    open(J, "w").close(); os.chmod(J, 0o666)
    os.makedirs(f"{HOME}/.local/bin", exist_ok=True)
    open(f"{HOME}/.local/bin/logger", "w").write(f"""#!/usr/bin/python3
import json, os, sys, time
assert sys.argv[1:4] == ["-t", "adminpanel-deploy", "--"]
open("{J}", "a").write(json.dumps({{"MESSAGE": sys.argv[4], "_UID": str(os.getuid()), "__REALTIME_TIMESTAMP": str(int(time.time() * 1000000))}}) + "\\n")
""")
    os.chmod(f"{HOME}/.local/bin/logger", 0o755); subprocess.run(["chown", "-R", f"{U1}:{U1}", f"{HOME}/.local"], check=True)
    open("/srv/ap-git-journalctl", "w").write(f"#!/bin/sh\ncat {J}\n"); os.chmod("/srv/ap-git-journalctl", 0o755)
    deploys.JOURNALCTL = "/srv/ap-git-journalctl"
    def alarm():
        """The alerts from the journal alone, as the panel finds them with no connection."""
        deploys._read["t"] = 0
        return [x["id"].split(":")[0] + " " + x["detail"] for x in alerts.deploy_alerts({})]
    crontab = lambda: subprocess.run(["crontab", "-u", U1, "-l"], capture_output=True, text=True).stdout
    HEAD0 = lambda: g("rev-parse", "HEAD").strip()
    mine = "# my own\n5 4 * * * /bin/true 100%\n"
    subprocess.run(["crontab", "-u", U1, "-"], input=mine, text=True, check=True)

    g("init", "-q", "-b", "main"); put("a.txt", "one\n"); g("add", "-A"); g("commit", "-qm", "First")
    code, j = save()
    check(code == 409 and "Push it first" in j["detail"] and not os.path.exists(B), f"no remote branch to look at: said: {j}")
    g("init", "-q", "--bare", "-b", "main", REM, cwd=HOME); g("remote", "add", "origin", REM); g("push", "-q", "-u", "origin", "main"); g("clone", "-q", REM, OT, cwd=HOME)
    d = dep()
    check(d["deploy"] is None and d["runs"] == [] and not d["busy"], f"nothing set up: {d}")
    for bad in ({"every": 0}, {"minutes": 0}, {"x": 1}):
        check(save(**bad)[0] == 422, f"refused: {bad}")
    code, j = save(service="web")
    check(code == 409 and "Use sudo" in j["detail"] and not os.path.exists(B), f"a service without sudo: said, nothing kept: {j}")
    CMD = "id -un > ../who; echo \"it's $DEPLOY_OLD $DEPLOY_NEW\"; cat a.txt"
    code, j = save(command=CMD)
    check(code == 200 and dep()["deploy"]["command"] == CMD and oct(os.stat(B).st_mode & 0o777) == "0o700" and os.stat(f"{B}/run.py").st_uid == pwd.getpwnam(U1).pw_uid, f"set up: {code} {j}")
    ct = crontab()
    check(ct.startswith(mine) and ct.count("adminpanel-deploy/run.py") == 1, f"one line more in the crontab: {ct!r}")
    save(command=CMD)
    check(crontab() == ct, "saving again adds no second one")

    code, d = look()
    check(code == 200 and d["runs"] == [], f"nothing new: no run: {d['runs']}")
    new = push("a.txt", "two\n")
    old = g("rev-parse", "HEAD").strip()
    code, d = look()
    r = d["runs"][0]
    check(r["ok"] and r["from"] == old and r["to"] == new and g("rev-parse", "HEAD").strip() == new and open(f"{HOME}/who").read() == U1 + "\n", f"pulled, and the command ran as the account: {r}")
    code, j = get("deploy/log", t=r["t"])
    check(code == 200 and f"it's {old} {new}\ntwo\n" in j["log"] and "a.txt" in j["log"], f"its output: {j}")
    check(get("deploy/log", t=1)[0] == 409, "no such run")
    code, d = look()
    check(len(d["runs"]) == 1, "not run again without new commits")
    code, d = look(again=True)
    check(len(d["runs"]) == 2 and d["runs"][0]["ok"] and d["runs"][0]["by"] == "Run again", f"Run again: {d['runs'][0]}")

    # 7.9.130: all of them
    every = lambda: cl.get("/api/fs/git/deploy/all").json()
    c0 = CONN["c"]; c0.last = 12345.0
    e = every(); x = e["deploys"][0]
    check([a["user"] for a in e["accounts"]] == [U1] and len(e["deploys"]) == 1 and x["root"] == R and x["account"] == U1 and x["on"] and x["every"] == 1 and x["run"]["ok"], f"the one deploy: {str(x)[:300]}")
    check(x["live"]["head"] == HEAD0() and x["live"]["there"] and len(x["live"]["runs"]) == 2 and x["live"]["cron"] is False and x["live"]["busy"] is False, "with all there is to see, as it is connected")
    check(c0.last == 12345.0, "looking does not keep a connection open")
    c0.last = time.time(); keep = dict(fs.pool); fs.pool.clear(); e = every(); fs.pool.update(keep)
    check(e["accounts"] == [] and e["deploys"][0]["live"] is None and e["deploys"][0]["run"]["ok"] and e["deploys"][0]["subject"], "not connected: still listed, without the rest")
    code, j = do("deploy/switch", on=False)
    check(code == 200 and crontab() == mine and every()["deploys"][0]["on"] is False and dep()["deploy"]["command"] == CMD, f"turned off, its settings kept: {j}")
    g("switch", "-q", "-c", "elsewhere"); code, j = do("deploy/switch", on=True)
    check(code == 409 and "checked out" in j["detail"], f"on, with another branch checked out: refused: {j}")
    g("switch", "-q", "main"); g("branch", "-q", "-D", "elsewhere"); code, j = do("deploy/switch", on=True)
    check(code == 200 and "run.py" in crontab() and every()["deploys"][0]["on"], "on again")
    deploys.known["f" * 16] = {**dict(deploys.known.items())[x["id"]], "root": "/home/x/removed"}
    check(len(every()["deploys"]) == 1, "one removed behind the panel's back is forgotten")

    # a failure: once, until there is another commit
    save(command="echo no good; exit 7")
    push("a.txt", "three\n")
    code, d = look()
    check(not d["runs"][0]["ok"] and d["runs"][0]["step"] == "command" and "status 7" in d["runs"][0]["why"] and open(f"{R}/a.txt").read() == "three\n", f"a command that fails: {d['runs'][0]}")
    code, d = look()
    check(len(d["runs"]) == 3, "not tried over and over")
    # the panel hears of it from the journal alone
    K = dict(deploys.known.items())[d["id"]]
    deploys.known[d["id"]] = {**K, "run": None}
    al = alarm()
    check(len(al) == 1 and "status 7" in al[0] and U1 in al[0], f"an alert, from the journal: {al}")
    g("config", "x.y", "z")                      # (keeps the repository as it was)
    save(command="true"); look(again=True); deploys.known[d["id"]] = {**K, "run": {**K["run"], "ok": False}} if K["run"] else K
    check(alarm() == [], "gone once a run works")
    # one that hangs, with a child; and a lot of output; and one that leaves something in the background
    cfgf = f"{B}/{d['id']}.json"
    save(command="(sleep 300; echo late > ../late) & sleep 300")
    c = json.load(open(cfgf)); c["minutes"] = 0.05; open(cfgf, "w").write(json.dumps(c))
    code, d = look(again=True)
    check(not d["runs"][0]["ok"] and "so it was stopped" in d["runs"][0]["why"] and d["runs"][0]["seconds"] < 15 and not subprocess.run(["pgrep", "-u", U1, "-x", "sleep"], capture_output=True).stdout, f"one that hangs: stopped with what it started: {d['runs'][0]}")
    save(command="head -c 3000000 /dev/zero | tr '\\0' x")
    code, d = look(again=True)
    j = get("deploy/log", t=d["runs"][0]["t"])[1]
    check(d["runs"][0]["ok"] and len(j["log"]) < 210000 and "more output than is kept" in j["log"], f"3 MB of output: {len(j['log'])} kept")
    save(command="(sleep 20) & echo started")
    code, d = look(again=True)
    check(d["runs"][0]["ok"] and d["runs"][0]["seconds"] < 10, f"something left running does not hold it up: {d['runs'][0]}")

    # in the way of a pull: said once, nothing lost
    save(command="echo x")
    n = len(dep()["runs"])
    push("a.txt", "four\n"); put("a.txt", "mine\n")
    code, d = look(); code, d = look()
    check(len(d["runs"]) == n + 1 and "not committed" in d["runs"][0]["why"] and open(f"{R}/a.txt").read() == "mine\n", f"changes not committed: said once, kept: {d['runs'][0]}")
    g("checkout", "-q", "--", "a.txt"); code, d = look()
    check(d["runs"][0]["ok"] and open(f"{R}/a.txt").read() == "four\n", "out of the way: deployed")
    put("a.txt", "mine\n"); push("a.txt", "four b\n"); look()
    check(any("not pulled" in x for x in alarm()), "in the way: an alert")
    g("checkout", "-q", "--", "a.txt"); g("pull", "-q"); code, d = look()
    check(d["runs"][0].get("cleared") and alarm() == [], f"pulled by hand instead: cleared: {d['runs'][0]}")
    put("b.txt", "b\n"); g("add", "-A"); g("commit", "-qm", "here"); push("c.txt", "c\n")
    h = g("rev-parse", "HEAD"); code, d = look()
    check("need a merge" in d["runs"][0]["why"] and g("rev-parse", "HEAD") == h, f"both sides moved: {d['runs'][0]['why']}")
    g("reset", "-q", "--hard", "origin/main"); g("switch", "-q", "-c", "side")
    push("c.txt", "cc\n"); code, d = look()
    check("not main" in d["runs"][0]["why"], f"another branch checked out: {d['runs'][0]['why']}")
    g("switch", "-q", "main"); code, d = look()
    check(d["runs"][0]["ok"], "back on it: deployed")
    os.rename(REM, REM + "x"); n = len(d["runs"])
    code, d = look()
    check(len(d["runs"]) == n and d["fetch"], f"the remote is away: shown, not a failed run each time: {d['fetch'][:80]}")
    check(alarm() == [], "away for a moment: no alert")
    stf = f"{B}/{d['id']}.state"; st = json.load(open(stf)); st["away"] -= 4000; open(stf, "w").write(json.dumps(st)); look(); look()
    al = alarm()
    check(len(al) == 1 and al[0].startswith("deploy-away ") and open(J).read().count(" away ") == 1, f"away for an hour: one alert: {al}")
    code, j = save(command="echo x", every=7)
    check(code == 400 and dep()["deploy"]["every"] == 1, f"and settings are not saved while it is: {j}")
    os.rename(REM + "x", REM); code, d = look()
    check(d["fetch"] == "" and alarm() == [], "back again")
    # 7.9.128: going back by itself. The command fails while bad.txt is there
    HEAD = lambda: g("rev-parse", "HEAD").strip()
    UC = "test ! -e bad.txt; r=$?; echo \"ran at $(git rev-parse HEAD) $DEPLOY_NEW\" >> ../ran; exit $r"
    save(command=UC, undo=True)
    push("a.txt", "good\n"); code, d = look(); good = HEAD()
    check(d["runs"][0]["ok"] and d["held"] == "", f"a good one: {d['runs'][0]}")
    bad = push("bad.txt", "bad\n"); put("notes.txt", "mine\n"); put("c.txt", "my change\n")
    code, d = look(); r = d["runs"][0]
    check(not r["ok"] and r["to"] == bad and r["back"] == {"to": good, "ok": True, "why": ""} and HEAD() == good and not os.path.exists(f"{R}/bad.txt"), f"it failed, and went back: {r}")
    check(open(f"{HOME}/ran").read().splitlines()[-2:] == [f"ran at {bad} {bad}", f"ran at {good} {good}"], "the command ran for both")
    check(open(f"{R}/notes.txt").read() == "mine\n" and open(f"{R}/c.txt").read() == "my change\n", "changes not committed, and new files, are as they were")
    check(d["held"] == bad and any("went back to " + good[:7] in x and "runs as before" in x for x in alarm()), f"held, and the alert says so: {alarm()}")
    n = len(d["runs"]); code, d = look()
    check(len(d["runs"]) == n and HEAD() == good and d["held"] == bad and alarm(), "the held one is not pulled again, and the alert stays")
    code, d = look(again=True)
    check(d["runs"][0]["ok"] and HEAD() == good and alarm() == [], "Run again runs the good one")
    code, d = look(release=True)
    check(not d["runs"][0]["ok"] and d["runs"][0]["back"]["ok"] and HEAD() == good, "Deploy it anyway: tried again, and undone again")
    os.remove(f"{OT}/bad.txt"); fixed = push("fix.txt", "fixed\n"); code, d = look()
    check(d["runs"][0]["ok"] and HEAD() == fixed and d["held"] == "" and open(f"{R}/c.txt").read() == "my change\n", f"another commit: deployed: {d['runs'][0]}")
    # it goes back past one that failed without being undone
    save(command=UC, undo=False); put("bad.txt", "1\n", OT); push("a.txt", "b1\n"); look()
    save(command=UC, undo=True); push("a.txt", "b2\n"); code, d = look()
    check(d["runs"][0]["back"]["to"] == fixed and HEAD() == fixed, "to the last one that worked, not the one just before")
    # its own command changed a file that differs: not touched, and said
    save(command="echo made >> a.txt; exit 1", undo=True); b3 = push("a.txt", "b3\n"); code, d = look(); r = d["runs"][0]
    check(r["back"]["ok"] is False and "not committed" in r["back"]["why"] and HEAD() == b3 and open(f"{R}/a.txt").read() == "b3\nmade\n" and d["held"] == "", f"in the way of going back: left as it is: {r}")
    check(any("It did not go back" in x for x in alarm()), f"and the alert says so: {alarm()}")
    g("checkout", "-q", "--", "a.txt")
    # when asked
    save(command="true"); os.remove(f"{OT}/bad.txt"); ok2 = push("a.txt", "ok2\n"); look()
    for to, want in (("f" * 40, "an earlier run"), (b3, "an earlier run"), (ok2, "at that commit now")):
        code, j = do("deploy/run", back=to)
        check(code == 409 and want in j["detail"], f"can't go back to {to[:7]}: {j}")
    check(do("deploy/run", back="HEAD~1")[0] == 422 and do("deploy/run", back=fixed, again=True)[0] == 400, "a commit's full name only, and one thing at a time")
    put("here.txt", "h\n"); g("add", "here.txt"); g("commit", "-qm", "only here")
    code, j = do("deploy/run", back=fixed)
    check(code == 409 and "Push them first" in j["detail"], f"commits only here are not lost: {j}")
    g("reset", "-q", "--keep", "HEAD~1")
    code, d = look(back=fixed)
    check(d["runs"][0]["ok"] and d["runs"][0]["by"] == "Go back" and HEAD() == fixed and d["held"] == ok2 and d["head"] == fixed, f"back to an earlier run: {d['runs'][0]}")
    check("Went back from" in get("deploy/log", t=d["runs"][0]["t"])[1]["log"], "its output says so")
    code, d = look(); check(HEAD() == fixed, "and it stays there")
    # cut off after it moved back
    stf = f"{B}/{d['id']}.state"; st = json.load(open(stf)); st.update(back_to=fixed, back_from=ok2); open(stf, "w").write(json.dumps(st))
    code, d = look(); check(d["runs"][0]["by"].startswith("cut off") and HEAD() == fixed and d["held"] == ok2, f"cut off: finished: {d['runs'][0]}")
    g("pull", "-q"); code, d = look(); check(d["held"] == "" and HEAD() == ok2, "pulled by hand: nothing is held any more")
    g("checkout", "-q", "--", "c.txt"); os.remove(f"{R}/notes.txt")
    # cut off between the pull and the command
    stf = f"{B}/{d['id']}.state"; st = json.load(open(stf)); st["pending"] = g("rev-parse", "HEAD").strip(); st["pending_from"] = "0" * 40; open(stf, "w").write(json.dumps(st))
    code, d = look()
    check(d["runs"][0]["by"].startswith("cut off") and d["runs"][0]["ok"], f"cut off: runs again: {d['runs'][0]}")
    code, d2 = look(); check(d2["runs"][0]["t"] == d["runs"][0]["t"], "once")
    # one at a time
    save(command="sleep 4"); do("deploy/run", again=True); time.sleep(1.5)
    d = dep()
    check(d["busy"] and d["now"] and do("deploy/run", again=True)[0] == 409 and save()[0] == 409 and do("deploy/remove")[0] == 409, "while one runs: no second, no change")
    for _ in range(60):
        if not dep()["busy"]:
            break
        time.sleep(0.2)

    # the service: a sudo rule for exactly that
    sudo = lambda on: cl.post("/api/fs/sudo", params=Q, json={"on": True, "password": PW[U1]} if on else {"on": False})
    RULE = f"/etc/sudoers.d/adminpanel-deploy-{d['id']}"
    sudo(True)
    code, j = save(command="echo x", service="nope")
    check(code == 400 and "no service nope.service" in j["detail"] and not os.path.exists(RULE) and dep()["deploy"]["service"] == "", f"no such service: {j}")
    code, j = save(command="id -un", service="web")
    check(code == 200 and oct(os.stat(RULE).st_mode & 0o777) == "0o440" and os.stat(RULE).st_uid == 0 and open(RULE).read().splitlines()[1] == f"{U1} ALL=(root) NOPASSWD: /usr/local/sbin/systemctl restart web.service", f"the rule: {code} {j}")
    check(subprocess.run(["visudo", "-c"], capture_output=True).returncode == 0 and len([x for x in os.listdir("/etc/sudoers.d") if "deploy" in x]) == 1, "sudo's rules are sound, nothing left beside it")
    sudo(False)
    as1 = lambda *a: subprocess.run(["runuser", "-u", U1, "--", "sudo", "-n", *a], capture_output=True).returncode
    check(as1("/usr/local/sbin/systemctl", "restart", "down.service") != 0 and as1("id") != 0, "it allows nothing else")
    code, d = look(again=True)
    j = get("deploy/log", t=d["runs"][0]["t"])[1]
    check(d["runs"][0]["ok"] and restarts() == ["root web.service"] and f"\n{U1}\n" in j["log"], f"restarted, as root; the command not: {d['runs'][0]} {j}")
    code, j = save(command="exit 1", service="web.service")
    check(code == 200, "other settings change without sudo")
    code, d = look(again=True)
    check(restarts() == ["root web.service"], "a command that fails: no restart")
    check(save(service="")[0] == 409 and save(service="down")[0] == 409 and do("deploy/remove")[0] == 409, "changing or removing the rule needs sudo")
    sudo(True); save(service="down"); code, d = look(again=True)
    check(d["runs"][0]["step"] == "service" and "failed 5 seconds later" in d["runs"][0]["why"] and open(RULE).read().count("NOPASSWD") == 1 and "down.service" in open(RULE).read(), f"a service that does not stay up: {d['runs'][0]}")

    # by itself, from the account's cron, with no connection of the panel
    save(command="date > ../by-cron"); sudo(False)
    check(not os.path.exists(RULE), "no service any more: no rule")
    new = push("a.txt", "from cron\n")
    CRON = subprocess.Popen(["cron", "-f"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    t0 = time.time()
    while time.time() - t0 < 150 and not os.path.exists(f"{HOME}/by-cron"):
        time.sleep(1)
    d = ran(1)
    check(os.path.exists(f"{HOME}/by-cron") and d["runs"][0]["to"] == new and d["runs"][0]["by"] == "check" and d["cron"], f"deployed by itself after {int(time.time() - t0)} s: {d['runs'][0]}")
    check(not subprocess.run(["find", HOME, "-user", "root"], capture_output=True, text=True).stdout, "nothing of root's in the account")
    code, j = save(on=False)
    check(crontab() == mine and dep()["deploy"]["on"] is False, "off: its line is gone, the others stay")
    save(); n = len(dep()["runs"])
    for _ in range(max(0, 22 - n)):
        look(again=True)
    files = os.listdir(B); d = dep()
    check(len(d["runs"]) == 20 and len([x for x in files if x.endswith(".log")]) <= 20, f"20 runs kept, and their output: {len(d['runs'])} {len(files)}")
    code, j = do("deploy/remove")
    check(code == 200 and os.listdir(B) == ["run.py"] and crontab() == mine and dep()["deploy"] is None, f"removed: nothing left but the program: {j} {os.listdir(B)}")
    check(dict(deploys.known.items()) == {}, "and the panel forgets it")
    # set up by an earlier version: its program is brought up to date when it is looked at
    save(); open(f"{B}/run.py", "a").write("# old\n"); dep()
    check(open(f"{B}/run.py").read() == deploys.SRC, "an older program is replaced")
    # the repository's folder is gone
    check(cl.get("/api/fs/git/deploy/gone", params=Q).json() == {"gone": []}, "none is gone")
    os.rename(R, R + "-x")
    x = every()["deploys"][0]
    check(x["live"]["there"] is False and x["live"]["head"] == "", "listed as gone on the page")
    check(cl.get("/api/fs/git/deploy/gone", params=Q).json()["gone"] == [{"root": R, "service": ""}], "its folder is gone: listed")
    code, j = do("deploy/remove")
    check(code == 200 and crontab() == mine and os.listdir(B) == ["run.py"], f"and can be removed: {code} {j}")
    os.rename(R + "-x", R)
    check({a[2] for a, k in logged} >= {"fs_git_deploy_set", "fs_git_deploy_run", "fs_git_deploy_remove"} and "no good" not in str(logged), "audited, without the command")
    sshd.kill()
finally:
    if globals().get("CRON"):
        CRON.kill()
    try:
        sshd.kill()
    except NameError:
        pass
    for c in list(fs.pool.values()):
        try:
            c.client.close()
        except Exception:
            pass
    cleanup()
print(f"\n{len(fails)} failed" if fails else "\nall passed")
sys.exit(1 if fails else 0)
