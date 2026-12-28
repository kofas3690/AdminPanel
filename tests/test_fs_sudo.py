"""7.9.110: sudo in the File manager, against a real SSH server and the real sudo.

It makes three throwaway Linux accounts (one in the sudo group, one not, one whose sudo asks no password), starts its own
sshd on a free port of 127.0.0.1 with password sign-in, and drives the File manager through FastAPI: turning sudo on with
a wrong password (refused, counted), the right one (on), reading, writing and listing what only root may, new files owned
by root, copy and delete through sudo, the audit log saying "(sudo)", turning it off (root's files refused again), an
account that may not use sudo (refused, its password not counted), a NOPASSWD account, the time limit, and the password
never being in a log, an answer or a command line.

It changes the machine (accounts, a sudoers file), so it runs only as root with ADMINPANEL_SUDO_TEST=1 (in a throwaway
container or VM), and says so and passes otherwise."""
import os, shutil, socket, subprocess, sys, tempfile, time
os.environ.setdefault("ADMINPANEL_DATA", tempfile.mkdtemp())
sys.path.insert(0, os.getcwd())
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)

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
    for p in ("/root/ap-sudo-secret.txt", "/root/ap-sudo-new.txt", "/root/ap-sudo-copy"):
        subprocess.run(["rm", "-rf", p])

cleanup()
try:
    for u in (U1, U2, U3):
        subprocess.run(["useradd", "-m", "-s", "/bin/bash", u], check=True)
        subprocess.run(["chpasswd"], input=f"{u}:{PW[u]}\n", text=True, check=True)
    subprocess.run(["usermod", "-aG", "sudo", U1], check=True)
    with open(SUDOERS, "w") as f:
        f.write(f"{U3} ALL=(ALL) NOPASSWD: ALL\n")
    os.chmod(SUDOERS, 0o440)
    with open("/root/ap-sudo-secret.txt", "w") as f:
        f.write("only root\n")
    os.chmod("/root/ap-sudo-secret.txt", 0o600)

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
    r = cl.get("/api/fs/read", params={**Q, "path": "/root/ap-sudo-secret.txt"})
    check(r.status_code == 403, f"without sudo, root's file is refused: {r.status_code}")
    r = cl.post("/api/fs/sudo", params=Q, json={"on": True, "password": ""})
    check(r.status_code == 400 and "password" in r.json()["detail"], f"no password: asked for one: {r.status_code} {r.text[:120]}")
    r = cl.post("/api/fs/sudo", params=Q, json={"on": True, "password": "wrong-one"})
    check(r.status_code == 403 and "did not accept" in r.json()["detail"] and c1.sudo is None, f"a wrong password: refused: {r.status_code} {r.text[:120]}")
    check(any(k.get("why") == "wrong password" for a, k in logged), "audited as a wrong password")
    import loginlock
    loginlock.note_right(loginlock.key("testclient", "boss"))
    r = cl.post("/api/fs/sudo", params=Q, json={"on": True, "password": PW[U1]})
    check(r.status_code == 200 and r.json() == {"sudo": True, "sudo_left": fs.SUDO_MAX} and c1.sudo["server"] in fs.SFTP_SERVERS,
          f"the right password: on: {r.status_code} {r.text[:200]}")
    r = cl.get("/api/fs/accounts")
    check(r.json()[0]["sudo"] is True and 0 < r.json()[0]["sudo_left"] <= fs.SUDO_MAX, f"the account says sudo: {r.json()}")
    r = cl.get("/api/fs/read", params={**Q, "path": "/root/ap-sudo-secret.txt"})
    check(r.status_code == 200 and "only root" in r.json().get("text", ""), f"with sudo, root's file is read: {r.status_code} {r.text[:120]}")
    r = cl.get("/api/fs/list", params={**Q, "path": "/root"})
    check(r.status_code == 200 and "ap-sudo-secret.txt" in r.text, f"root's folder is listed: {r.status_code}")
    ver = cl.get("/api/fs/read", params={**Q, "path": "/root/ap-sudo-secret.txt"}).json().get("version")
    r = cl.put("/api/fs/write", params=Q, json={"path": "/root/ap-sudo-secret.txt", "text": "changed by sudo\n", "version": ver})
    check(r.status_code == 200 and open("/root/ap-sudo-secret.txt").read() == "changed by sudo\n" and os.stat("/root/ap-sudo-secret.txt").st_uid == 0,
          f"root's file is saved, still root's: {r.status_code} {r.text[:200]}")
    r = cl.post("/api/fs/newfile", params=Q, json={"path": "/root/ap-sudo-new.txt"})
    check(r.status_code == 200 and os.stat("/root/ap-sudo-new.txt").st_uid == 0, f"a new file there is root's: {r.status_code} {r.text[:200]}")
    r = cl.post("/api/fs/mkdir", params=Q, json={"path": "/root/ap-sudo-copy"})
    r = cl.post("/api/fs/copy", params=Q, json={"paths": ["/root/ap-sudo-new.txt"], "dest": "/root/ap-sudo-copy"})
    check(r.status_code == 200 and os.path.exists("/root/ap-sudo-copy/ap-sudo-new.txt"), f"copy through sudo (a command): {r.status_code} {r.text[:200]}")
    r = cl.post("/api/fs/delete", params=Q, json={"paths": ["/root/ap-sudo-copy"]})
    check(r.status_code == 200 and not os.path.exists("/root/ap-sudo-copy"), f"delete through sudo: {r.status_code} {r.text[:200]}")
    check(any(k.get("target") == f"{U1} (sudo)" and a[2] == "fs_write" for a, k in logged), "the audit log says (sudo)")
    r = cl.post("/api/fs/sudo", params=Q, json={"on": False})
    check(r.status_code == 200 and c1.sudo is None, "off")
    r = cl.get("/api/fs/read", params={**Q, "path": "/root/ap-sudo-secret.txt"})
    check(r.status_code == 403, f"off: root's file is refused again: {r.status_code}")
    # the time limit
    cl.post("/api/fs/sudo", params=Q, json={"on": True, "password": PW[U1]})
    c1.sudo["until"] = time.time() - 1
    r = cl.get("/api/fs/read", params={**Q, "path": "/root/ap-sudo-secret.txt"})
    check(r.status_code == 403 and c1.sudo is None, f"after its time it is off by itself: {r.status_code}")
    # its password changed while on
    cl.post("/api/fs/sudo", params=Q, json={"on": True, "password": PW[U1]})
    c1.sudo["pw"] = "no-longer-right"
    r = cl.get("/api/fs/list", params={**Q, "path": "/root"})
    check(r.status_code == 409 and "turned off" in r.json()["detail"] and c1.sudo is None, f"a password that stopped working: turned off: {r.status_code} {r.text[:200]}")
    r = cl.get("/api/fs/list", params={**Q, "path": f"/home/{U1}"})
    check(r.status_code == 200, f"the connection itself still works: {r.status_code} {r.text[:200]}")

    # an account that may not use sudo
    connect(U2)
    n0 = sum(1 for a, k in logged if k.get("why") == "wrong password")
    r = cl.post("/api/fs/sudo", params={"user": U2}, json={"on": True, "password": PW[U2]})
    check(r.status_code == 403 and "may not use sudo" in r.json()["detail"], f"not in sudoers: refused: {r.status_code} {r.text[:200]}")
    check(sum(1 for a, k in logged if k.get("why") == "wrong password") == n0, "and not counted as a wrong password")
    # an account whose sudo asks no password
    c3 = connect(U3)
    r = cl.post("/api/fs/sudo", params={"user": U3}, json={"on": True})
    check(r.status_code == 200 and c3.sudo["pw"] is None, f"NOPASSWD: on without a password: {r.status_code} {r.text[:200]}")
    r = cl.get("/api/fs/read", params={"user": U3, "path": "/root/ap-sudo-secret.txt"})
    check(r.status_code == 200 and "changed by sudo" in r.json().get("text", ""), f"and reads root's file: {r.status_code}")
    r = cl.post("/api/fs/copy", params={"user": U3}, json={"paths": ["/root/ap-sudo-new.txt"], "dest": "/tmp"})
    check(r.status_code == 200 and os.path.exists("/tmp/ap-sudo-new.txt"), f"and a command: {r.status_code} {r.text[:200]}")
    subprocess.run(["rm", "-f", "/tmp/ap-sudo-new.txt"])

    # the password is never kept anywhere but the connection
    text = repr(logged)
    check(PW[U1] not in text and PW[U3] not in text, "no password in the audit log")
    ps = subprocess.run(["ps", "-eo", "args"], capture_output=True, text=True).stdout
    check(PW[U1] not in ps, "nor on a command line")
    src = open("static/files.html").read() + open("static/page/files.js").read()
    check('U("sudo")' in src and "sudopass" in src and "Use sudo" in src, "the page has it")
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
