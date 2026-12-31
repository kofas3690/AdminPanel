"""7.9.122: Git in the File manager, against a real SSH server, the real git and a real remote (a bare repository here).

A repository's branch, changes, diffs, history; commit of chosen files only, others (staged ones too) left as they are; a
rename, a deletion, a first commit, odd names; the identity asked for once; pull only ever forward; a merge refused; a
repository of another account refused; and git never runs as root, even with sudo on (shown with a hook that writes who it
is). The real part runs only as root with ADMINPANEL_SUDO_TEST=1; the quick checks always."""
import os, pwd, shutil, socket, subprocess, sys, tempfile, time
os.environ.setdefault("ADMINPANEL_DATA", tempfile.mkdtemp())
sys.path.insert(0, os.getcwd())
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)

import gitrepo
Z = "\0"
b, f = gitrepo.parse_status(Z.join(["# branch.oid " + "a" * 40, "# branch.head main", "# branch.upstream origin/main", "# branch.ab +2 -1",
    "1 .M N... 100644 100644 100644 " + "1" * 40 + " " + "2" * 40 + " a b.txt", "2 R. N... 100644 100644 100644 " + "1" * 40 + " " + "1" * 40 + " R100 new.txt",
    "old.txt", "u UU N... 100644 100644 100644 100644 " + "1" * 40 + " " + "2" * 40 + " " + "3" * 40 + " c.txt", "? dir/", ""]))
check(b == {"head": "a" * 40, "branch": "main", "upstream": "origin/main", "ahead": 2, "behind": 1}, "the branch line")
check([(x["path"], x["orig"], x["what"]) for x in f] == [("a b.txt", "", "Changed"), ("new.txt", "old.txt", "Renamed"), ("c.txt", "", "Conflict"), ("dir/", "", "New")], f"the files: {f}")
check(not gitrepo.ID_RE.match("--output=x") and not gitrepo.ID_RE.match("HEAD") and bool(gitrepo.ID_RE.match("abcdef1")), "only a commit id is a commit")
check("need a merge or a rebase" in gitrepo.remote_problem("fatal: Not possible to fast-forward, aborting.", "Not pulled") and "no one can type" in gitrepo.remote_problem(
    "fatal: could not read Username for 'https://github.com': terminal prompts disabled", "Not pulled"), "why a pull did not work")
js, html = open("static/page/files.js").read(), open("static/files.html").read()
check('post("git/commit"' in js and 'post("git/pull"' in js and 'id="gitdlg"' in html and 'id="gitbtn"' in html, "the page has it")
check('f.what !== "Conflict" && f.x !== "?"' in js, "brand-new files start unticked")
check("gitrepo" in open("packaging/build.sh").read() and "tmux, git" in open("packaging/build.sh").read() and "tmux, git" in open("packaging/rpm/build-rpm.sh").read()
      and '"git:Git' in open("packaging/files/usr/sbin/adminpanel-selfcheck").read(), "packaged, git with it, and in the self-check")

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
    code, j = get()
    check(code == 200 and j == {"repo": False}, f"a folder that is not a repository: said: {j}")
    code, j = get("log")
    check(code == 400 and "not in a Git repository" in j["detail"], "and has no history")

    g("init", "-q", "-b", "main")
    put("index.html", "<h1>hi</h1>\n"); put("css/a b.css", "body{}\n"); put("na\u00efve.txt", "x\n")
    code, j = get()
    check(code == 200 and j["repo"] and j["root"] == R and j["branch"] == "main" and j["head"] == "" and {x["path"] for x in j["files"]} == {"index.html", "css/", "na\u00efve.txt"},
          f"a new repository: {j}")
    code, j = get("log")
    check(code == 200 and j == {"commits": [], "more": False}, f"no commits yet: {j}")
    code, j = get("diff", file="index.html")
    check(code == 200 and "+<h1>hi</h1>" in j["diff"], "a new file, all of it added")
    code, j = do("commit", files=["index.html", "css/"], message="First")
    check(code == 400 and "name and email" in j["detail"], f"no identity: asked for: {code} {j}")
    code, j = do("commit", files=["index.html", "css/"], message="First", name="Ama <x>", email="ama@example.com")
    check(code == 400, "a name with < in it: refused")
    code, j = do("commit", files=["index.html", "css/"], message="First: it's \"quoted\" $HOME `id`", name="Ama Mensah", email="ama@example.com")
    check(code == 200 and j["files"] == 2, f"the first commit: {j}")
    check(g("log", "-1", "--format=%an <%ae>|%s").strip() == "Ama Mensah <ama@example.com>|First: it's \"quoted\" $HOME `id`", "its author and message as typed")
    code, j = get()
    check([x["path"] for x in j["files"]] == ["na\u00efve.txt"] and j["identity"]["name"] == "Ama Mensah", f"the file not chosen is left: {j['files']}")
    check(os.stat(f"{R}/.git/index").st_uid == pwd.getpwnam(U1).pw_uid, "the repository's files stay the account's")

    # chosen files only: another file staged stays staged and out of the commit
    put("index.html", "<h1>hello</h1>\n"); put("staged.txt", "s\n"); g("add", "staged.txt"); g("mv", "css/a b.css", "css/main.css"); os.remove(f"{R}/na\u00efve.txt")
    put("*.txt", "a star\n"); put("-dash", "d\n")
    code, j = get()
    by = {x["path"]: x for x in j["files"]}
    check(by["css/main.css"]["what"] == "Renamed" and by["css/main.css"]["orig"] == "css/a b.css" and by["staged.txt"]["what"] == "New", f"what each change is: {by}")
    code, j = get("diff", file="css/main.css")
    check(code == 200 and "rename from css/a b.css" in j["diff"], "a rename is shown as one")
    code, j = do("commit", files=["index.html", "css/main.css", "*.txt", "-dash"], message="Second")
    check(code == 200, f"committed: {j}")
    got = sorted(g("-c", "core.quotePath=false", "show", "--name-status", "--format=", "-M", "HEAD").strip().splitlines())
    check(got == ["A\t*.txt", "A\t-dash", "M\tindex.html", "R100\tcss/a b.css\tcss/main.css"], f"only what was chosen (* is just a name): {got}")
    check(g("diff", "--cached", "--name-only").strip() == "staged.txt", "the other staged file is still staged")
    code, j = do("commit", files=["index.html"], message="Nothing")
    check(code == 409, "a file with no changes: refused")
    code, j = do("commit", files=["../../etc/passwd"], message="x")
    check(code == 409, "a path outside: refused")
    g("commit", "-qm", "staged one", "staged.txt")
    put("na\u00efve.txt", "back\n"); do("commit", files=["na\u00efve.txt"], message="Back"); os.remove(f"{R}/na\u00efve.txt")
    code, j = do("commit", files=["na\u00efve.txt"], message="Remove it")
    check(code == 200 and "D\tna\u00efve.txt" in g("-c", "core.quotePath=false", "show", "--name-status", "--format=", "HEAD"), f"a deletion: {j}")

    code, j = get("log")
    check(code == 200 and [x["subject"] for x in j["commits"]][0] == "Remove it" and j["commits"][-1]["author"] == "Ama Mensah" and not j["more"], f"the history: {[x['subject'] for x in j['commits']]}")
    second = next(x["id"] for x in j["commits"] if x["subject"] == "Second")
    code, j = get("show", id=second)
    check(code == 200 and j["message"] == "Second" and "-<h1>hi</h1>" in j["diff"] and "+<h1>hello</h1>" in j["diff"], "one commit, what it changed")
    for bad, want in (("--output=/tmp/x", 400), ("HEAD", 400), ("0" * 40, 404)):
        check(get("show", id=bad)[0] == want, f"show {bad[:20]}: {want}")

    # pull from a real remote
    code, j = do("pull")
    check(code == 400 and "does not follow" in j["detail"], f"no remote: said: {j}")
    g("init", "-q", "--bare", "-b", "main", f"{HOME}/remote.git", cwd=HOME); g("remote", "add", "origin", f"{HOME}/remote.git"); g("push", "-q", "-u", "origin", "main")
    code, j = do("pull")
    check(code == 200 and j["changed"] is False, f"up to date: {j}")
    g("clone", "-q", f"{HOME}/remote.git", f"{HOME}/other", cwd=HOME)
    for i in (1, 2):
        put(f"new{i}.txt", "n\n", f"{HOME}/other"); g("add", "-A", cwd=f"{HOME}/other"); g("commit", "-qm", f"remote {i}", cwd=f"{HOME}/other")
    g("push", "-q", cwd=f"{HOME}/other")
    code, j = do("pull")
    check(code == 200 and j["changed"] and j["commits"] == 2 and os.path.exists(f"{R}/new2.txt"), f"two new commits: {j}")
    put("new1.txt", "remote again\n", f"{HOME}/other"); g("commit", "-qam", "remote 3", cwd=f"{HOME}/other"); g("push", "-q", cwd=f"{HOME}/other")
    put("new1.txt", "mine, not committed\n")
    code, j = do("pull")
    check(code == 400 and "write over changes" in j["detail"] and open(f"{R}/new1.txt").read() == "mine, not committed\n", f"changes not committed are never written over: {j}")
    do("commit", files=["new1.txt"], message="mine")
    before = g("rev-parse", "HEAD")
    code, j = do("pull")
    check(code == 400 and "need a merge or a rebase" in j["detail"] and g("rev-parse", "HEAD") == before, f"both sides moved: nothing done: {j}")
    code, j = get()
    check((j["ahead"], j["behind"]) == (1, 1), f"one to push, one to pull: {j['ahead']} {j['behind']}")
    subprocess.run(["runuser", "-u", U1, "--", "env", "-i", "PATH=/usr/bin:/bin", f"HOME={HOME}", "GIT_CONFIG_NOSYSTEM=1", "git", "-C", R, "-c", "user.name=Ama", "-c", "user.email=a@example.com", "merge", "-q", "origin/main"], capture_output=True)
    code, j = get()
    check(j["state"] == "a merge" and any(x["what"] == "Conflict" for x in j["files"]), f"in the middle of a merge: said: {j['state']}")
    check(do("commit", files=["new1.txt"], message="x")[0] == 409 and do("pull")[0] == 409, "no commit or pull in the middle of it")
    g("merge", "--abort")

    # git never runs as root, even with sudo on; looking starts no programs of the repository's
    cl.post("/api/fs/sudo", params=Q, json={"on": True, "password": PW[U1]})
    open(f"{R}/.git/hooks/pre-commit", "w").write(f"#!/bin/sh\nid -un > {HOME}/hook-ran\n"); os.chmod(f"{R}/.git/hooks/pre-commit", 0o755)
    g("config", "core.fsmonitor", f"touch {HOME}/fsmonitor-ran; false"); g("config", "diff.external", f"touch {HOME}/ext-ran; false")
    for x in ("fsmonitor-ran", "ext-ran"):
        if os.path.exists(f"{HOME}/{x}"):
            os.remove(f"{HOME}/{x}")
    put("index.html", "<h1>sudo</h1>\n")
    code, j = get()
    get("diff", file="index.html")
    check(code == 200 and j["sudo"] is True and not os.path.exists(f"{HOME}/fsmonitor-ran") and not os.path.exists(f"{HOME}/ext-ran"), "looking starts no program of the repository's")
    g("config", "--unset", "core.fsmonitor")
    code, j = do("commit", files=["index.html"], message="with sudo on")
    who = open(f"{HOME}/hook-ran").read().strip() if os.path.exists(f"{HOME}/hook-ran") else "(no hook)"
    check(code == 200 and who == U1, f"with sudo on, the hook ran as the account, not root: {code} {who}")
    check(os.stat(f"{R}/.git/HEAD").st_uid == pwd.getpwnam(U1).pw_uid and not subprocess.run(["find", R, "-user", "root"], capture_output=True, text=True).stdout, "and nothing in it became root's")
    open(f"{R}/.git/hooks/pre-commit", "w").write("#!/bin/sh\necho 'the linter says no' >&2\nexit 1\n")
    put("index.html", "<h1>bad</h1>\n")
    code, j = do("commit", files=["index.html"], message="refused")
    check(code == 400 and "the linter says no" in j["detail"], f"a hook that refuses: its words: {j}")
    # another account's repository
    O = f"/srv/ap-git-{os.getpid()}"
    os.makedirs(O); shutil.chown(O, U2, U2); g("init", "-q", cwd=O, u=U2)
    r = cl.get("/api/fs/git", params={**Q, "path": O})
    check(r.status_code == 403 and "another account" in r.json()["detail"], f"another account's repository: refused: {r.status_code} {r.text[:120]}")
    check(sum(1 for a, k in logged if a[2] == "fs_git_commit") >= 4 and any(a[2] == "fs_git_pull" for a, k in logged), "audited")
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
