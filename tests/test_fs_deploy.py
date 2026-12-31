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
import gitrepo, deploys
js, html = open("static/page/files.js").read(), open("static/files.html").read()
check('post("git/deploy"' in js and 'post("git/deploy/run"' in js and 'post("git/deploy/remove"' in js and 'id="gtabd"' in html, "the page has it")
check(" deployer deploys " in open("packaging/build.sh").read() and "cron | cron-daemon" in open("packaging/build.sh").read() and "cronie" in open("packaging/rpm/build-rpm.sh").read(), "packaged, with cron")
for a, want in (("myapp.service", 1), ("a@b.service", 1), ("x", 0), ("-x.service", 0), ("a b.service", 0), ("a,b.service", 0), ("a.service, ALL", 0), ("*.service", 0), ("a.service\n", 0)):
    check(bool(deploys.SERVICE.fullmatch(a)) == bool(want), f"a service: {a!r}")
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
    def look(again=False, wait=30):
        """Look now, until it has finished."""
        before = dep()["checked"]
        time.sleep(1.05)
        code, j = do("deploy/run", again=again)
        if code != 200:
            return code, j
        for _ in range(wait * 5):
            d = dep()
            if d["checked"] > before and not d["busy"]:
                return code, d
            time.sleep(0.2)
        return 0, d
    crontab = lambda: subprocess.run(["crontab", "-u", U1, "-l"], capture_output=True, text=True).stdout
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

    # a failure: once, until there is another commit
    save(command="echo no good; exit 7")
    push("a.txt", "three\n")
    code, d = look()
    check(not d["runs"][0]["ok"] and d["runs"][0]["step"] == "command" and "status 7" in d["runs"][0]["why"] and open(f"{R}/a.txt").read() == "three\n", f"a command that fails: {d['runs'][0]}")
    code, d = look()
    check(len(d["runs"]) == 3, "not tried over and over")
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
    code, j = save(command="echo x", every=7)
    check(code == 400 and dep()["deploy"]["every"] == 1, f"and settings are not saved while it is: {j}")
    os.rename(REM + "x", REM); code, d = look()
    check(d["fetch"] == "", "back again")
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
