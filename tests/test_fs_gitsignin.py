"""7.9.125: Git's sign-in to GitHub and Clone in the File manager, against a real SSH server that plays GitHub: an account
called git whose shell answers as GitHub's does and serves real repositories.

The key is made once and never over another; only its public half is shown; GitHub's host key is checked from the first
connection and a different one refused; Clone never writes over anything, takes only https and ssh addresses and no
passwords; and all of it is the account's own, even with sudo on. The real part runs only as root with
ADMINPANEL_SUDO_TEST=1 (and only where there is no account called git); the quick checks always."""
import os, pwd, shutil, socket, subprocess, sys, tempfile, time
os.environ.setdefault("ADMINPANEL_DATA", tempfile.mkdtemp())
sys.path.insert(0, os.getcwd())
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)

import gitrepo, gitsignin
from fastapi import HTTPException
import base64, hashlib
fp = base64.b64encode(hashlib.sha256(base64.b64decode(gitsignin.HOST_KEY.split()[1])).digest()).decode().rstrip("=")
check(fp == "+DiY3wvvV6TuJJhbpZisF/zLDA0zPMSvHdkr4UvCOqU", "GitHub's host key has the fingerprint GitHub publishes")
def addr(a):
    try:
        return gitsignin.clone_address(a)[1]
    except HTTPException as e:
        return "password" if "password" in e.detail else "no"
for a, want in (("https://github.com/kofas3690/AdminPanel", "AdminPanel"), ("https://github.com/k/a.git/", "a"), ("git@github.com:k/my.app.git", "my.app"), ("git@host:solo.git", "solo"), ("ssh://git@h.example:2222/srv/x.git", "x"),
                ("https://ama:tok@github.com/k/a", "password"), ("https://tok@github.com/k/a", "password"), ("ssh://a:b@h/x", "password"), ("ext::sh -c id", "no"), ("file:///etc", "no"), ("/etc", "no"), ("../x", "no"), ("-u@h:x", "no"),
                ("--upload-pack=id", "no"), ("git@-oProxyCommand=id:x", "no"), ("ssh://-oProxyCommand=id/x", "no"), ("git@h:-x", "no"), ("http://github.com/k/a", "no"), ("git://h/x", "no"), ("https://h/a b", "no"), ("https://h/a\nb", "no"), ("ftp://h/x", "no")):
    check(addr(a) == want, f"address {a!r}: {addr(a)}")
for a, want in (("https://github.com/k/a.git", ("k", "a")), ("https://ama:tok@github.com/k/a.b/", ("k", "a.b")), ("http://www.github.com/k/a", ("k", "a")), ("https://github.com.evil.example/k/a", None), ("https://github.com/k", None), ("git@github.com:k/a.git", None)):
    m = gitsignin.HTTPS_RE.match(a)
    check((m and m.groups()) == want, f"a GitHub https address: {a}")
T = gitsignin.test_answer
check(T(1, "Hi kofas3690! You've successfully authenticated, but GitHub does not provide shell access.")["name"] == "kofas3690" and T(1, "Hi k/app! You've successfully authenticated, but")["repo"], "the name GitHub knows the key by; a deploy key is for one repository")
check("does not know this key" in T(255, "git@github.com: Permission denied (publickey).")["why"] and "port 22" in T(255, "ssh: connect to host github.com port 22: Connection timed out")["why"] and "DNS" in T(255, "ssh: Could not resolve hostname github.com")["why"], "why it did not work")
js, html = open("static/page/files.js").read(), open("static/files.html").read()
check(all(f'post("git/{x}"' in js for x in ("clone", "signin/key", "signin/test", "signin/remote")) and all(f'id="{x}"' in html for x in ("ghbtn", "ghdlg", "gclone", "ghpub")), "the page has them")
check(" gitsignin " in open("packaging/build.sh").read() and "ssh-keygen:openssh-client " in open("packaging/files/usr/sbin/adminpanel-selfcheck").read(), "packaged, and ssh-keygen in the self-check")

SSHD = shutil.which("sshd") or next((p for p in ("/usr/sbin/sshd", "/usr/bin/sshd") if os.path.exists(p)), "")
if os.getuid() != 0 or os.environ.get("ADMINPANEL_SUDO_TEST") != "1" or not SSHD or not shutil.which("sudo") or not shutil.which("useradd") or not shutil.which("git") or (lambda: subprocess.run(["id", "git"], capture_output=True).returncode == 0)():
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
    for u in (U1, U2, U3, "git"):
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
    app.include_router(gitsignin.router)
    gitsignin.audit = gitrepo.audit = lambda *a, **k: logged.append((a, k))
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

    # an account that plays GitHub
    HUB = "/srv/ap-git-hub"
    os.makedirs(HUB); os.chmod(HUB, 0o755)
    open(f"{HUB}/shell", "w").write("""#!/bin/sh
if [ "$1" = -c ]; then
  case "$2" in git-upload-pack*|git-receive-pack*) p=${2#*\\'}; p=${p%\\'*}; p=${p#/}; [ -d "/srv/ap-git-hub/$p" ] || { echo 'ERROR: Repository not found.' >&2; exit 1; }
    exec ${2%% *} "/srv/ap-git-hub/$p";; esac
fi
echo "Hi kofas3690! You've successfully authenticated, but GitHub does not provide shell access." >&2
exit 1
""")
    os.chmod(f"{HUB}/shell", 0o755)
    subprocess.run(["useradd", "-m", "-s", f"{HUB}/shell", "git"], check=True)
    subprocess.run(["chpasswd"], input="git:N0body!knows-this\n", text=True, check=True)
    subprocess.run(["git", "-c", "safe.directory=*", "init", "-q", "--bare", "-b", "main", f"{HUB}/kofas3690/app.git"], check=True)
    subprocess.run(["chown", "-R", "git:git", f"{HUB}/kofas3690"], check=True)
    SSH = f"{HOME}/.ssh"
    CFG = f"Host github.com\n    HostName 127.0.0.1\n    Port {PORT}\n    HostKeyAlias github.com"      # no new line at the end
    def own(p):
        subprocess.run(["chown", "-R", f"{U1}:{U1}", p], check=True)
    os.makedirs(SSH, exist_ok=True); open(f"{SSH}/config", "w").write(CFG); os.chmod(f"{SSH}/config", 0o600); os.chmod(SSH, 0o755); own(SSH)
    real_key = gitsignin.HOST_KEY
    test_key = " ".join(open(f"{W}/host.pub").read().split()[:2])
    known = lambda: open(f"{SSH}/known_hosts").read() if os.path.exists(f"{SSH}/known_hosts") else ""
    def allow(pub):
        d = "/home/git/.ssh"
        os.makedirs(d, exist_ok=True); open(f"{d}/authorized_keys", "w").write(pub + "\n"); os.chmod(d, 0o700); os.chmod(f"{d}/authorized_keys", 0o600)
        subprocess.run(["chown", "-R", "git:git", d], check=True)

    code, j = get("signin")
    check(code == 200 and j == {"account": U1, "key": None, "locked": [], "remotes": []}, f"no key yet: {j}")
    r = cl.post("/api/fs/git/signin/test", params=Q)
    check(r.status_code == 409, "nothing to test yet")
    mk = lambda: cl.post("/api/fs/git/signin/key", params=Q)
    test = lambda: cl.post("/api/fs/git/signin/test", params=Q).json()
    r = mk(); k = r.json().get("key", {})
    check(r.status_code == 200 and k["file"] == f"{SSH}/id_ed25519" and k["public"].startswith("ssh-ed25519 ") and k["fingerprint"].startswith("SHA256:"), f"a key: {r.status_code} {r.text[:300]}")
    st = os.stat(f"{SSH}/id_ed25519")
    check(oct(st.st_mode & 0o777) == "0o600" and st.st_uid == pwd.getpwnam(U1).pw_uid and oct(os.stat(SSH).st_mode & 0o777) == "0o700", "private to the account")
    check("PRIVATE" not in r.text and open(f"{SSH}/config").read() == CFG, "only the public half shown; the settings not touched when ssh uses it anyway")
    was = open(f"{SSH}/id_ed25519").read()
    check(mk().status_code == 409 and open(f"{SSH}/id_ed25519").read() == was, "a second one: refused, the first left")

    d = test()
    check(not d["ok"] and "does not have the key kept" in d["why"] and real_key in known(), f"a server that is not GitHub: refused on the very first connection: {d}")
    d = test()
    check(not d["ok"] and known().count("github.com") == 1, "and again; its entry is not added twice or changed")
    gitsignin.HOST_KEY = test_key
    open(f"{SSH}/known_hosts", "w").write("other.example ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIOMqqnkVzrm0SdG6UOoqKLsabgH5C9okWi0dh2l9GKJl"); own(SSH)
    d = test()
    check(not d["ok"] and "does not know this key yet" in d["why"], f"not added on GitHub yet: {d}")
    check(len(known().splitlines()) == 2 and known().startswith("other.example "), "the known hosts that were there are kept, each on its line")
    allow(k["public"])
    d = test()
    check(d == {"ok": True, "name": "kofas3690", "repo": False, "why": ""}, f"added: it works: {d}")

    # clone, change and push, with the key
    def clone(address, name="", dir=HOME):
        r = cl.post("/api/fs/git/clone", params=Q, json={"dir": dir, "address": address, "name": name})
        return r.status_code, r.json()
    A = "git@github.com:kofas3690/app.git"
    code, j = clone(A)
    check(code == 200 and j["path"] == f"{HOME}/app" and os.path.isdir(f"{HOME}/app/.git"), f"cloned (an empty repository): {code} {j}")
    code, j = clone(A)
    check(code == 409, f"again into the same name: refused: {j}")
    g("switch", "-q", "-c", "main", cwd=f"{HOME}/app") if g("symbolic-ref", "--short", "HEAD", cwd=f"{HOME}/app").strip() != "main" else None
    put("readme.txt", "hi\n", f"{HOME}/app"); g("add", "-A", cwd=f"{HOME}/app"); g("commit", "-qm", "First", cwd=f"{HOME}/app")
    code, j = (lambda r: (r.status_code, r.json()))(cl.post("/api/fs/git/push", params=Q, json={"path": f"{HOME}/app"}))
    check(code == 200 and subprocess.run(["git", "-c", "safe.directory=*", "-C", f"{HUB}/kofas3690/app.git", "log", "-1", "--format=%s", "main"], capture_output=True, text=True).stdout == "First\n", f"pushed with it: {code} {j}")
    code, j = clone(A, "a copy")
    check(code == 200 and open(f"{HOME}/a copy/readme.txt").read() == "hi\n", f"another name, with a space: {j}")
    code, j = clone("ssh://git@github.com/kofas3690/app.git", "third")
    check(code == 200, f"an ssh:// address: {code} {j}")
    code, j = clone("git@github.com:kofas3690/nope.git")
    check(code == 400 and "no such repository" in j["detail"] and not os.path.exists(f"{HOME}/nope"), f"not there: said, and nothing left: {j}")
    os.symlink("/nowhere", f"{HOME}/lnk")
    check(clone(A, "lnk")[0] == 409, "a broken link in the way: refused")
    for bad in ("..", ".", "a/b", "x\ny"):
        check(clone(A, bad)[0] == 400, f"a folder called {bad!r}: refused")
    check(clone(A, "--bare")[0] == 200 and os.path.isdir(f"{HOME}/--bare/.git"), "a name that looks like an option is just a name")
    code, j = clone(A, "x", "/etc")
    check(code == 400 and not os.path.exists("/etc/x"), f"a folder the account may not write in: {j}")
    g("config", "--global", "url.ext::touch /tmp/ap-ext-ran .insteadOf", "https://evil.example/", cwd=HOME)
    code, j = clone("https://evil.example/x")
    check(code == 400 and not os.path.exists("/tmp/ap-ext-ran"), f"only https and ssh, whatever Git's settings turn it into: {j}")
    code, j = clone("https://127.0.0.1:1/x.git")
    check(code == 400 and not os.path.exists(f"{HOME}/x"), f"no server there: {j}")

    # an https remote to SSH; a token in it goes
    g("init", "-q", "-b", "main"); g("remote", "add", "origin", "https://ama:s3cret@github.com/kofas3690/app.git"); g("remote", "add", "else", "https://example.com/x.git")
    code, j = get("signin")
    check([x["name"] for x in j["remotes"]] == ["origin"] and j["remotes"][0]["ssh"] == A and "s3cret" not in str(j), f"offered for GitHub's only: {j['remotes']}")
    code, j = do("signin/remote", remote="origin")
    check(code == 200 and g("remote", "get-url", "origin").strip() == A and "s3cret" not in open(f"{R}/.git/config").read(), f"changed: {j}")
    check(do("fetch")[0] == 200 and get("signin")[1]["remotes"] == [], "and it fetches")
    check(do("signin/remote", remote="else")[0] == 409 and do("signin/remote", remote="origin")[0] == 409 and do("signin/remote", remote="-x")[0] == 404, "no other remote is changed")

    # a key with a passphrase is there: a second one, and it is used; the first is left
    subprocess.run(["runuser", "-u", U1, "--", "ssh-keygen", "-q", "-p", "-P", "", "-N", "a phrase", "-f", f"{SSH}/id_ed25519"], check=True, stdout=subprocess.DEVNULL)
    was = open(f"{SSH}/id_ed25519").read()
    code, j = get("signin")
    check(j["key"] is None and j["locked"] == [f"{SSH}/id_ed25519"], f"a passphrase: can't be used here: {j}")
    r = mk(); k2 = r.json().get("key", {})
    check(r.status_code == 200 and k2["file"] == f"{SSH}/id_ed25519_github" and open(f"{SSH}/id_ed25519").read() == was, f"a second key: {r.text[:300]}")
    cfg = open(f"{SSH}/config").read()
    check(cfg.startswith(CFG + "\n") and cfg.count("IdentityFile") == 2, "named in the settings, after what was there")
    d = test(); check(not d["ok"], "GitHub does not know the new one")
    allow(k2["public"])
    d = test(); check(d["ok"], f"now it does: {d}")
    check(mk().status_code == 409, "no third")

    # with sudo on: still the account's
    cl.post("/api/fs/sudo", params=Q, json={"on": True, "password": PW[U1]})
    code, j = clone(A, "sudo-on")
    check(code == 200 and test()["ok"] and get("signin")[1]["key"]["file"] == k2["file"] and not subprocess.run(["find", HOME, "-user", "root"], capture_output=True, text=True).stdout.replace(f"{HOME}/lnk\n", ""), f"with sudo on, nothing of root's: {j}")
    check({a[2] for a, k in logged} >= {"fs_git_key", "fs_git_signin_test", "fs_git_clone", "fs_git_remote"} and "s3cret" not in str(logged) and "PRIVATE" not in str(logged), "audited")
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
