"""7.9.115: what is using space in a folder, against a real SSH server, the real du and df (and sudo).

A folder's direct contents, files and folders and hidden ones, biggest first, with what each is and the disk it is on;
folders it may not read counted, and measured with sudo; the biggest USAGE_MOST shown, said; Delete never takes a folder
the server needs. The real part runs only as root with ADMINPANEL_SUDO_TEST=1; the quick checks run always."""
import os, shutil, socket, subprocess, sys, tempfile, time
os.environ.setdefault("ADMINPANEL_DATA", tempfile.mkdtemp())
sys.path.insert(0, os.getcwd())
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)

js, html = open("static/page/files.js").read(), open("static/files.html").read()
check('U("usage"' in js and 'id="usagedlg"' in html and "Space&hellip;" in html, "the page has it")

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
    subprocess.run(["/bin/sh", "-c", "rm -rf /srv/ap-usage-* /var/ap-usage-dir /etc/ap-usage-file"])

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
    T = f"/srv/ap-usage-{os.getpid()}"
    def mk(rel, size):
        p = f"{T}/{rel}"
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "wb") as f:
            f.write(os.urandom(size))
    mk("videos/a.mp4", 3_000_000); mk("videos/b.mp4", 2_000_000); mk("logs/app.log", 500_000); mk("big.iso", 4_000_000)
    mk(".cache/x.bin", 1_000_000); mk("small.txt", 10); mk("locked/secret.bin", 2_500_000)
    os.symlink("/usr", f"{T}/link-to-usr")             # never followed
    subprocess.run(["chown", "-R", f"{U1}:{U1}", T], check=True)
    subprocess.run(["chown", "-R", "root:root", f"{T}/locked"], check=True); os.chmod(f"{T}/locked", 0o700)
    r = cl.get("/api/fs/usage", params={**Q, "path": T})
    j = r.json()
    names = [x["name"] for x in j["items"]]
    check(r.status_code == 200 and names[:2] == ["videos", "big.iso"] and ".cache" in names and "small.txt" in names, f"biggest first, hidden too: {names}")
    by = {x["name"]: x for x in j["items"]}
    check(by["videos"]["type"] == "dir" and by["big.iso"]["type"] == "file" and by["link-to-usr"]["type"] == "link" and by["link-to-usr"]["size"] < 100000,
          f"what each is; a link is not followed: {by['link-to-usr']}")
    check(4_900_000 <= by["videos"]["size"] <= 5_200_000 and j["total"] >= sum(x["size"] for x in j["items"]), f"sizes and the total: {by['videos']['size']} {j['total']}")
    check(j["denied"] == 1 and by["locked"]["size"] < 100000, f"a folder it may not read: counted: {j['denied']}")
    check(j["disk"] and j["disk"]["size"] > 0 and j["disk"]["mount"].startswith("/"), f"the disk: {j['disk']}")
    check(j["partial"] is False and j["more"] is False and j["path"] == T, "measured whole")
    r = cl.get("/api/fs/usage", params={**Q, "path": f"{T}/videos"})
    check([x["name"] for x in r.json()["items"]] == ["a.mp4", "b.mp4"], "one level down")
    fs.USAGE_MOST = 2
    j = cl.get("/api/fs/usage", params={**Q, "path": T}).json()
    check(len(j["items"]) == 2 and j["more"] is True, "the biggest USAGE_MOST, said")
    fs.USAGE_MOST = 300
    j = cl.get("/api/fs/usage", params={**Q, "path": "/"}).json()
    check("/usr" in j["system"] and "/etc" in j["system"] and "/srv" in j["system"], "folders the server needs are named")
    os.makedirs("/var/ap-usage-dir", exist_ok=True); open("/etc/ap-usage-file", "w").write("x")
    check("/var/ap-usage-dir" in cl.get("/api/fs/usage", params={**Q, "path": "/var"}).json()["system"], "a folder right inside /var is named too")
    for bad in ("/usr", "/etc", "/var/lib", "/var/ap-usage-dir", "/etc/ssh", "/var/lib/dpkg"):
        r = cl.post("/api/fs/delete", params=Q, json={"paths": [bad]})
        check(r.status_code == 400 and "needs" in r.json()["detail"], f"Delete of {bad}: refused")
    check(os.path.isdir("/usr/bin") and os.path.isdir("/var/ap-usage-dir") and os.path.isdir("/etc/ssh"), "and nothing was touched")
    cl.post("/api/fs/sudo", params=Q, json={"on": True, "password": PW[U1]})
    r = cl.post("/api/fs/delete", params=Q, json={"paths": ["/var/ap-usage-dir"]})
    check(r.status_code == 400 and os.path.isdir("/var/ap-usage-dir"), "not even with sudo")
    r = cl.post("/api/fs/delete", params=Q, json={"paths": ["/etc/ap-usage-file"]})
    check(r.status_code == 200 and not os.path.exists("/etc/ap-usage-file"), "a file right inside /etc can be deleted (with sudo)")
    cl.post("/api/fs/sudo", params=Q, json={"on": False})
    os.rmdir("/var/ap-usage-dir")
    r = cl.post("/api/fs/delete", params=Q, json={"paths": [f"{T}/big.iso"]})
    check(r.status_code == 200 and not os.path.exists(f"{T}/big.iso"), "a file in it: deleted")
    cl.post("/api/fs/sudo", params=Q, json={"on": True, "password": PW[U1]})
    j = cl.get("/api/fs/usage", params={**Q, "path": T}).json()
    by = {x["name"]: x for x in j["items"]}
    check(j["denied"] == 0 and by["locked"]["size"] >= 2_500_000, f"with sudo, the locked folder is measured: {by['locked']['size']}")
    check(any(a[2] == "fs_usage" for a, k in logged), "audited")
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
