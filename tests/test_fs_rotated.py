"""7.9.117: ways to free space in the File manager's Space dialog. The old rotated logs in /var/log (.gz, .xz, .1, .old)
are measured and, with sudo, removed, never the logs being written; the other ways (package cache, journal, old kernels,
kits, crash reports, old snaps, Docker) use the panel's own tools and pages, which the page calls. Against a real SSH
server, find and sudo; runs only as root with ADMINPANEL_SUDO_TEST=1 (it removes the machine's old rotated logs); the
quick checks always."""
import os, shutil, socket, subprocess, sys, tempfile, time
os.environ.setdefault("ADMINPANEL_DATA", tempfile.mkdtemp())
sys.path.insert(0, os.getcwd())
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)

js, html = open("static/page/files.js").read(), open("static/files.html").read()
check('U("rotated")' in js and 'U("rotated/clean")' in js and '"/api/freespace/apt-clean"' in js and '"/api/logclean/vacuum"' in js
      and '"/dockerclean.html"' in js and 'id="utips"' in html, "the Space dialog has the ways to free space")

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
    subprocess.run(["rm", "-rf", "/var/log/ap-rot-test"])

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
    D = "/var/log/ap-rot-test"
    os.makedirs(D, exist_ok=True)
    def mk(n, size):
        open(f"{D}/{n}", "wb").write(b"x" * size)
    for n in ("app.log", "app.log.1", "app.log.2.gz", "app.err.old", "big.log.3.xz", "notes.txt", "app.log.1.lock"):
        mk(n, 100_000)
    os.makedirs(f"{D}/locked", exist_ok=True); mk("locked/secret.log.1", 50_000); os.chmod(f"{D}/locked", 0o700)
    r = cl.get("/api/fs/rotated", params=Q)
    j0 = r.json()
    check(r.status_code == 200 and j0["count"] >= 4 and j0["bytes"] >= 400_000 and j0["denied"] >= 1 and j0["sudo"] is False, f"measured as the account: {j0}")
    r = cl.post("/api/fs/rotated/clean", params=Q)
    check(r.status_code == 403 and os.path.exists(f"{D}/app.log.1"), "without sudo: not removed")
    cl.post("/api/fs/sudo", params=Q, json={"on": True, "password": PW[U1]})
    j1 = cl.get("/api/fs/rotated", params=Q).json()
    check(j1["count"] == j0["count"] + 1 and j1["denied"] == 0, f"with sudo, the locked folder counted too: {j1}")
    r = cl.post("/api/fs/rotated/clean", params=Q)
    j = r.json()
    left = sorted(os.listdir(D))
    check(r.status_code == 200 and j["removed"] == j1["count"] and j["freed"] >= 450_000 and j["left"] == 0, f"removed: {j}")
    check(left == ["app.log", "app.log.1.lock", "locked", "notes.txt"] and os.listdir(f"{D}/locked") == [], f"the logs being written stay: {left}")
    check(cl.get("/api/fs/rotated", params=Q).json()["count"] == 0, "none left")
    check(any(a[2] == "fs_rotated_clean" for a, k in logged), "audited")
    shutil.rmtree(D)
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
