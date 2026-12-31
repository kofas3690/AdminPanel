"""7.9.124: Git in the File manager: fetch, push, branches and discard, against a real SSH server, the real git and a real
remote (a bare repository here).

A push never forces and never sends tags; a password in a remote's address is never shown; a switch never writes over
changes; and discarding always keeps what was there (versions or the recycle bin), or leaves the file alone. The real part
runs only as root with ADMINPANEL_SUDO_TEST=1; the quick checks always."""
import os, pwd, shutil, socket, subprocess, sys, tempfile, time
os.environ.setdefault("ADMINPANEL_DATA", tempfile.mkdtemp())
sys.path.insert(0, os.getcwd())
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)

import gitrepo
P = gitrepo.remote_problem
check(gitrepo.scrub("https://ama:s3cret@git.example.com/x.git and ssh://git@h/x") == "https://git.example.com/x.git and ssh://h/x", "no password in an address")
check("Pull first" in P(" ! [rejected]        main -> main (fetch first)", "Not pushed") and "refused it" in P("remote: error: GH006: Protected branch update failed\n ! [remote rejected] main -> main (protected branch hook declined)", "Not pushed")
      and "GH006" in P("remote: error: GH006: Protected branch update failed\n ! [remote rejected] main -> main (protected branch hook declined)", "Not pushed"), "why a push did not work")
js, html = open("static/page/files.js").read(), open("static/files.html").read()
check(all(f'post("git/{x}"' in js for x in ("fetch", "push", "switch", "discard")) and all(f'id="{x}"' in html for x in ("gfetch", "gpush", "gtabb", "gnewform")), "the page has them")
check("--force" not in open("gitrepo.py").read(), "never a push with force")

SSHD = shutil.which("sshd") or next((p for p in ("/usr/sbin/sshd", "/usr/bin/sshd") if os.path.exists(p)), "")
if os.getuid() != 0 or os.environ.get("ADMINPANEL_SUDO_TEST") != "1" or not SSHD or not shutil.which("sudo") or not shutil.which("useradd") or not shutil.which("git"):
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
    subprocess.run(["/bin/sh", "-c", "rm -rf /srv/ap-git-*"])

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
    gitrepo.audit = lambda *a, **k: logged.append((a, k))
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

    ROOTOWN = lambda: subprocess.run(["find", R, "-user", "root"], capture_output=True, text=True).stdout
    g("init", "-q", "-b", "main")
    put("a.txt", "one\n"); put("b c.txt", "two\n"); g("add", "-A")
    code, j = get()
    check(j["push"] is None and j["remotes"] == [], "no remote: nowhere to push")
    check(do("push")[0] == 409 and do("fetch")[0] == 409, "push and fetch refused")
    code, j = do("switch", branch="early", create=True)
    check(code == 409, "no new branch before the first commit")
    # discard before any commit: added files go to the bin and out of the index
    put("tmp.txt", "t\n"); g("add", "tmp.txt")
    code, j = do("discard", files=["tmp.txt"])
    check(code == 200 and j["binned"] == 1 and not os.path.exists(f"{R}/tmp.txt") and "tmp.txt" not in g("ls-files"), f"before the first commit: {code} {j}")
    g("commit", "-qm", "First")

    # push: a branch not on the remote yet, then commits, never tags, never force
    REM = f"{HOME}/remote.git"
    g("init", "-q", "--bare", "-b", "main", REM, cwd=HOME); g("remote", "add", "origin", REM)
    code, j = get()
    check(j["push"] == {"remote": "origin", "address": REM, "to": "main", "new": True}, f"not there yet: {j['push']}")
    g("tag", "-a", "v1", "-m", "v1"); g("config", "push.followTags", "true")
    code, j = do("push")
    check(code == 200 and j["new"] and g("rev-parse", "main", cwd=REM) == g("rev-parse", "main"), f"pushed: {code} {j}")
    check(g("tag", cwd=REM) == "", "no tags with it")
    code, j = get()
    check(j["upstream"] == "origin/main" and j["push"]["new"] is False and j["ahead"] == 0, "and it follows it now")
    put("a.txt", "one more\n"); g("commit", "-qam", "Second")
    code, j = do("push")
    check(code == 200 and j["commits"] == 1 and g("rev-parse", "main", cwd=REM) == g("rev-parse", "main"), f"one more: {j}")
    # someone else pushes: fetch says so; a push is refused
    g("clone", "-q", REM, f"{HOME}/other", cwd=HOME); OT = f"{HOME}/other"
    put("o.txt", "o\n", OT); g("add", "-A", cwd=OT); g("commit", "-qm", "theirs", cwd=OT); g("push", "-q", cwd=OT)
    g("switch", "-q", "-c", "far/away", cwd=OT); put("far.txt", "f\n", OT); g("add", "-A", cwd=OT); g("commit", "-qm", "far away", cwd=OT); g("push", "-q", "-u", "origin", "far/away", cwd=OT)
    head0 = g("rev-parse", "HEAD")
    code, j = do("fetch")
    check(code == 200 and j["behind"] == 1 and g("rev-parse", "HEAD") == head0 and not os.path.exists(f"{R}/o.txt"), f"fetch only looks: {j}")
    put("a.txt", "mine\n"); g("commit", "-qam", "Mine")
    theirs = g("rev-parse", "main", cwd=REM)
    code, j = do("push")
    check(code == 400 and "Pull first" in j["detail"] and g("rev-parse", "main", cwd=REM) == theirs, f"the remote has more: refused, nothing lost: {j}")
    g("config", "remote.origin.push", "+refs/heads/*:refs/heads/*")
    check(do("push")[0] == 400 and g("rev-parse", "main", cwd=REM) == theirs, "not forced by its config either")
    g("config", "--unset", "remote.origin.push"); g("reset", "-q", "--hard", "origin/main")
    open(f"{REM}/hooks/pre-receive", "w").write("#!/bin/sh\necho 'only on Mondays' >&2\nexit 1\n"); os.chmod(f"{REM}/hooks/pre-receive", 0o755)
    put("a.txt", "x\n"); g("commit", "-qam", "x")
    code, j = do("push")
    check(code == 400 and "only on Mondays" in j["detail"], f"the remote's own words: {j}")
    os.remove(f"{REM}/hooks/pre-receive")
    # an address with a password in it is never shown
    g("remote", "add", "zz", "https://ama:s3cret@127.0.0.1:9/x.git"); g("config", "branch.main.remote", "zz")
    code, j = get()
    check("s3cret" not in str(j) and j["push"]["address"] == "https://127.0.0.1:9/x.git", f"the address: {j['push']}")
    code, j = do("push")
    check(code == 400 and "s3cret" not in str(j), f"nor when it fails: {j}")
    g("config", "branch.main.remote", "origin"); g("remote", "remove", "zz")

    # branches
    code, j = get("branches")
    check(code == 200 and [(x["name"], x["remote"]) for x in j["branches"]] == [("main", False), ("origin/far/away", True)], f"the branches: {j}")
    code, j = do("switch", branch="origin/far/away")
    check(code == 200 and j["branch"] == "far/away" and get()[1]["upstream"] == "origin/far/away" and os.path.exists(f"{R}/far.txt"), f"a remote's branch, followed here: {j}")
    code, j = do("switch", branch="main")
    check(code == 200 and not os.path.exists(f"{R}/far.txt"), "back again")
    for bad, want in (("two words", 400), ("-f", 400), ("a..b", 400), ("HEAD", 400), ("main", 409)):
        code, j = do("switch", branch=bad, create=True)
        check(code == want, f"new branch {bad!r}: {want}: {j}")
    for bad in ("nope", "--detach", "v1", "HEAD"):
        check(do("switch", branch=bad)[0] == 404, f"switch to {bad}: not a branch")
    put("a.txt", "carried\n")
    code, j = do("switch", branch="feature/x", create=True)
    check(code == 200 and get()[1]["branch"] == "feature/x" and open(f"{R}/a.txt").read() == "carried\n", f"a new branch takes the changes along: {j}")
    check(get()[1]["push"]["new"] is True, "and is not on the remote yet")
    g("commit", "-qam", "on x"); put("a.txt", "not committed\n")
    code, j = do("switch", branch="main")
    check(code == 400 and "write over changes" in j["detail"] and open(f"{R}/a.txt").read() == "not committed\n" and get()[1]["branch"] == "feature/x", f"changes never written over: {j}")

    # discard
    VER = f"{HOME}/.local/share/adminpanel-versions"
    BIN = f"{HOME}/.local/share/Trash/files"
    kept = lambda rel: [open(f"{VER}/{x}").read() for x in sorted(os.listdir(VER)) if x.startswith(f"{R}/{rel}.".lstrip("/").replace("/", "%"))] if os.path.isdir(VER) else []
    code, j = do("discard", files=["a.txt"])
    check(code == 200 and j == {"discarded": 1, "kept": 1, "binned": 0, "failed": []} and open(f"{R}/a.txt").read() == "carried\n" and kept("a.txt") == ["not committed\n"], f"a change: put back, and kept: {j} {kept('a.txt')}")
    h = cl.get("/api/fs/history", params={**Q, "path": f"{R}/a.txt"}).json()
    check("not committed" not in str(h) and len(h.get("versions", h.get("copies", []))) == 1, f"the editor's History has it: {str(h)[:200]}")
    put("dir/new.txt", "brand new\n"); put("n2.txt", "n2\n"); os.remove(f"{R}/b c.txt")
    code, j = do("discard", files=["dir/", "n2.txt", "b c.txt"])
    check(code == 200 and j["discarded"] == 3 and j["binned"] == 2 and not os.path.exists(f"{R}/dir") and open(f"{R}/b c.txt").read() == "two\n" and os.path.exists(f"{BIN}/dir/new.txt"), f"a new folder and file to the bin, a deleted one back: {j}")
    # staged change, staged new, rename (changed too)
    put("a.txt", "staged\n"); put("s.txt", "s\n"); g("add", "a.txt", "s.txt"); g("mv", "b c.txt", "r.txt")
    code, j = do("discard", files=["a.txt", "s.txt", "r.txt"])
    check(code == 200 and j["discarded"] == 3 and get()[1]["files"] == [] and open(f"{R}/b c.txt").read() == "two\n" and not os.path.exists(f"{R}/r.txt") and os.path.exists(f"{BIN}/r.txt"), f"staged ones and a rename: {code} {j} {get()[1]['files']}")
    put("late.txt", "l\n"); g("add", "late.txt"); os.remove(f"{R}/late.txt")
    row = get()[1]["files"]
    code, j = do("discard", files=["late.txt"])
    check(code == 200 and get()[1]["files"] == [], f"added, then deleted from the disk: {row} {code} {j}")
    # only the chosen one; * is a name; a path not in the list
    put("a.txt", "A\n"); put("b c.txt", "B\n"); put("*.txt", "star\n")
    code, j = do("discard", files=["*.txt"])
    check(code == 200 and open(f"{R}/a.txt").read() == "A\n" and open(f"{R}/b c.txt").read() == "B\n" and not os.path.exists(f"{R}/*.txt"), "only that one (* is just a name)")
    check(do("discard", files=["../../etc/passwd"])[0] == 409, "a path outside: refused")
    # nothing kept: nothing changed
    shutil.rmtree(VER); open(VER, "w").write("in the way")
    code, j = do("discard", files=["a.txt"])
    check(code == 200 and j["discarded"] == 0 and len(j["failed"]) == 1 and open(f"{R}/a.txt").read() == "A\n", f"a version can't be kept: the file is left: {j}")
    os.remove(VER)
    # a link that was changed to a file and back; a changed link is not followed
    os.symlink("/etc/passwd", f"{R}/lnk"); g("add", "lnk"); g("commit", "-qm", "link", "lnk"); os.remove(f"{R}/lnk"); os.symlink("/etc/shadow", f"{R}/lnk"); os.lchown(f"{R}/lnk", pwd.getpwnam(U1).pw_uid, -1)
    code, j = do("discard", files=["lnk"])
    check(code == 200 and len(j["failed"]) == 1 and os.readlink(f"{R}/lnk") == "/etc/shadow", f"a changed link: left alone, and said: {j}")
    os.remove(f"{R}/lnk"); do("discard", files=["lnk"])

    # with sudo on: still the account, for all of it
    cl.post("/api/fs/sudo", params=Q, json={"on": True, "password": PW[U1]})
    put("n3.txt", "n3\n")
    code, j = do("discard", files=["a.txt", "b c.txt", "n3.txt"])
    check(code == 200 and j["discarded"] == 3 and os.path.exists(f"{BIN}/n3.txt") and not ROOTOWN() and os.stat(VER).st_uid == pwd.getpwnam(U1).pw_uid, f"with sudo on: its own versions and bin: {j}")
    code, j = do("push")
    check(code == 200 and j["new"] and not ROOTOWN() and not subprocess.run(["find", REM, "-user", "root"], capture_output=True, text=True).stdout.replace(f"{REM}/hooks/pre-receive\n", ""), f"push too: {j}")
    check(do("switch", branch="main")[0] == 200 and do("switch", branch="feature/x")[0] == 200 and not ROOTOWN(), "and a switch")

    # a very long list (more than one argument may hold): commit and discard
    names = [f"many/{'x' * 180}-{i:04}.txt" for i in range(900)]
    os.makedirs(f"{R}/many")
    for n in names:
        open(f"{R}/{n}", "w").write("1\n")
    put("a.txt", "z\n"); g("add", "many")
    code, j = do("commit", files=names, message="Many", name="Ama Mensah", email="ama@example.com")
    check(code == 200 and j["files"] == 900, f"900 long names in one commit: {code} {str(j)[:200]}")
    for n in names:
        open(f"{R}/{n}", "w").write("2\n")
    code, j = do("discard", files=names[:200])
    check(code == 200 and j["discarded"] == 200 and j["kept"] == 200 and open(f"{R}/{names[0]}").read() == "1\n" and open(f"{R}/{names[200]}").read() == "2\n", f"200 of them discarded: {code} {str(j)[:200]}")
    deep = f"{R}/" + "/".join(["d" * 200] * 4)
    os.makedirs(deep)
    for i in range(200):
        open(f"{deep}/{i}", "w").close()
    subprocess.run(["chown", "-R", f"{U1}:{U1}", R], check=True)
    for on in (True, False):
        cl.post("/api/fs/sudo", params=Q, json={"on": on, "password": PW[U1]} if on else {"on": False})
        r = cl.post("/api/fs/delete", params=Q, json={"paths": [f"{deep}/{i}" for i in range(200)]})
        check(r.status_code == 200 and os.listdir(deep) == [], f"200 long paths deleted in one go (sudo {on}): {r.status_code} {r.text[:200]}")
        for i in range(200):
            open(f"{deep}/{i}", "w").close()
        subprocess.run(["chown", "-R", f"{U1}:{U1}", R], check=True)
    check({a[2] for a, k in logged} >= {"fs_git_fetch", "fs_git_push", "fs_git_switch", "fs_git_discard"} and "s3cret" not in str(logged), "audited")
    sshd.kill()
finally:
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
