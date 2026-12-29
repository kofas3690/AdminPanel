"""7.9.114: finding files in the File manager, against a real SSH server and the real find (and sudo).

By name (a part, or a pattern, any case), kind, size (and empty), when changed; hidden files and folders only when asked;
links never followed (a loop is fine); odd names (tabs, newlines, other alphabets) come back whole; at most FIND_MOST
shown, said; folders it may not read counted, and found with sudo; the folder itself not a result; bad searches refused.
It changes the machine, so the real part runs only as root with ADMINPANEL_SUDO_TEST=1; the quick checks run always."""
import os, shutil, socket, subprocess, sys, tempfile, time
os.environ.setdefault("ADMINPANEL_DATA", tempfile.mkdtemp())
sys.path.insert(0, os.getcwd())
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)

import fs as fs0
from fastapi import HTTPException as HE
def argv(**k):
    return fs0.find_argv("/srv/x", fs0.FindBody(path="/srv/x", **k))
a = argv(name="log")
check(a[:5] == ["timeout", str(fs0.FIND_SECONDS), "find", "-P", "/srv/x"] and "-xdev" in a and ["-iname", "*log*"] == a[a.index("-iname"):a.index("-iname") + 2], "a part of the name")
check(argv(name="*.LOG")[argv(name="*.LOG").index("-iname") + 1] == "*.LOG", "a pattern as it is")
check("-xdev" not in argv(other_disks=True) and ".*" not in argv(hidden=True) and ".*" in argv(), "other disks, hidden")
a = argv(min_size=1000, max_size=5000, newer_days=7)
check(["-size", "+999c"] == a[a.index("-size"):a.index("-size") + 2] and "-5001c" in a and "-10080" in a, "size and age")
for bad, why in ((dict(name="a/b"), "a / in the name"), (dict(min_size=10, max_size=5), "sizes the wrong way"), (dict(newer_days=7, older_days=30), "ages that can't both be")):
    try:
        argv(**bad); check(False, f"refused: {why}")
    except HE as e:
        check(e.status_code == 400, f"refused: {why}")
js, html = open("static/page/files.js").read(), open("static/files.html").read()
check('U("find")' in js and 'id="finddlg"' in html and "Find&hellip;" in html, "the page has it")

SSHD = shutil.which("sshd") or next((p for p in ("/usr/sbin/sshd", "/usr/bin/sshd") if os.path.exists(p)), "")
if os.getuid() != 0 or os.environ.get("ADMINPANEL_SUDO_TEST") != "1" or not SSHD or not shutil.which("sudo") or not shutil.which("useradd"):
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
    subprocess.run(["/bin/sh", "-c", "rm -rf /srv/ap-find-*"])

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
    T = f"/srv/ap-find-{os.getpid()}"
    now = time.time()
    def mk(rel, size=10, days=0):
        p = f"{T}/{rel}"
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, "wb").write(b"x" * size)
        if days:
            os.utime(p, (now - days * 86400, now - days * 86400))
    mk("app/access.log", 5000); mk("app/error.LOG", 200, days=40); mk("app/conf/site.conf", 300); mk("app/conf/old.conf", 300, days=400)
    mk("big/data.bin", 3 * 1024 * 1024); mk("empty.txt", 0); os.makedirs(f"{T}/emptydir")
    mk(".hidden/secret.log", 50); mk("app/.env", 20)
    mk("odd/tab\there.txt", 5); mk("odd/new\nline.txt", 5); mk("odd/naïve résumé.txt", 5)
    os.symlink(T, f"{T}/app/loop")                 # a link back up: never followed
    mk("locked/inside.log", 10)
    subprocess.run(["chown", "-R", f"{U1}:{U1}", T], check=True)
    subprocess.run(["chown", "-R", "root:root", f"{T}/locked"], check=True); os.chmod(f"{T}/locked", 0o700)
    def fd(**k):
        r = cl.post("/api/fs/find", params=Q, json={"path": T, **k})
        return r.status_code, r.json()
    code, j = fd(name="log")
    names = sorted(x["name"] for x in j["items"])
    check(code == 200 and names == ["access.log", "error.LOG"], f"a part of the name, any case, no hidden: {names}")
    check(j["denied"] == 1, f"the folder it may not read is counted: {j['denied']}")
    x = next(i for i in j["items"] if i["name"] == "access.log")
    check(x["dir"] == f"{T}/app" and x["path"] == f"{T}/app/access.log" and x["size"] == 5000 and x["type"] == "file" and x["owner"] == U1 and abs(x["mtime"] - now) < 120, f"what a result says: {x}")
    _, j = fd(name="log", hidden=True)
    check(sorted(x["name"] for x in j["items"]) == ["access.log", "error.LOG", "secret.log"], "hidden too, when asked")
    _, j = fd(name="*.conf")
    check(sorted(x["name"] for x in j["items"]) == ["old.conf", "site.conf"], "a pattern")
    _, j = fd(name="conf", kind="dir")
    check([x["name"] for x in j["items"]] == ["conf"] and j["items"][0]["type"] == "dir", "folders only")
    _, j = fd(min_size=1024 * 1024)
    check([x["name"] for x in j["items"]] == ["data.bin"], "over 1 MB")
    _, j = fd(empty=True)
    check(sorted(x["name"] for x in j["items"]) == ["empty.txt", "emptydir"], f"empty: {[x['name'] for x in j['items']]}")
    _, j = fd(older_days=30, kind="file")
    check(sorted(x["name"] for x in j["items"]) == ["error.LOG", "old.conf"], "not changed for 30 days")
    _, j = fd(older_days=30, newer_days=365, kind="file")
    check(code == 200 and [x["name"] for x in j["items"]] == ["error.LOG"], "between")
    _, j = fd(newer_days=1, name=".conf")
    check([x["name"] for x in j["items"]] == ["site.conf"], "changed in the last day")
    _, j = fd(name="txt")
    got = sorted(x["name"] for x in j["items"])
    check(got == sorted(["empty.txt", "naïve résumé.txt", "new\nline.txt", "tab\there.txt"]), f"odd names come back whole: {got!r}")
    _, j = fd()
    check(all(x["path"] != T for x in j["items"]) and not any("/loop/" in x["path"] for x in j["items"]), "not the folder itself; a link is not followed")
    fs.FIND_MOST = 3
    _, j = fd()
    check(len(j["items"]) == 3 and j["more"] is True and j["most"] == 3, "at most FIND_MOST, said")
    fs.FIND_MOST = 1000
    cl.post("/api/fs/sudo", params=Q, json={"on": True, "password": PW[U1]})
    _, j = fd(name="inside")
    check([x["name"] for x in j["items"]] == ["inside.log"] and j["denied"] == 0, "with sudo, inside the locked folder too")
    code, j = fd(name="a/b")
    check(code == 400, "refused: a / in the name")
    check(any(a[2] == "fs_find" for a, k in logged), "audited")
    subprocess.run(["rm", "-rf", T])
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
