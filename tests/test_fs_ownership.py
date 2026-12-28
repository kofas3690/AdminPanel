"""7.9.111: owner, group and permissions in the File manager's Properties, against a real SSH server and the real sudo.

Checks (always): names are checked against this server's users and groups; a folder whose whole content changing would break
the server is refused. Then (as root with ADMINPANEL_SUDO_TEST=1, since it adds throwaway accounts): the list of users and
groups; the preview of a folder (how many files, folders and links, and who owns them now); chown without sudo refused
with a hint; chgrp to one of the account's own groups without sudo; chown with sudo of one file and of a folder and
everything in it (links changed themselves, never what they point to); chmod of a folder and everything in it (folders one
mode, files another, links left alone); system folders refused; the audit log."""
import os, pwd, shutil, socket, subprocess, sys, tempfile, time
os.environ.setdefault("ADMINPANEL_DATA", tempfile.mkdtemp())
sys.path.insert(0, os.getcwd())
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)

import fs as fs0
from fastapi import HTTPException as HE
def raises(f, *a):
    try:
        f(*a)
        return None
    except HE as e:
        return e
check(fs0._account("", "user") == "" and fs0._account("root", "user") == "root" and fs0._account("root", "group") == "root", "known names pass")
for bad in ("no-such-user-xyz", "a b", "-root", "x" * 40, "root;id"):
    e = raises(fs0._account, bad, "user")
    check(e is not None and e.status_code == 400, f"refused: {bad!r}")
for p in ("/", "/etc", "/usr", "/var/lib", "/home"):
    check(raises(fs0._not_system, p, "owner") is not None, f"the whole content of {p}: refused")
check(raises(fs0._not_system, "/srv/www", "owner") is None and raises(fs0._not_system, "/etc/nginx", "owner") is None, "a folder inside one: allowed")
js = open("static/page/files.js").read()
check('post("chown"' in js and 'U("ownership"' in js and 'U("owners")' in js and "And everything inside" in js and "file_mode" in js, "the page has it")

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
    subprocess.run(["groupdel", "apowngrp"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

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
    T = f"/srv/ap-own-{os.getpid()}"
    os.makedirs(f"{T}/site/sub")
    for f in ("site/a.txt", "site/sub/b.txt", "one.txt"):
        open(f"{T}/{f}", "w").write("x\n")
    os.symlink("/etc/hostname", f"{T}/site/link-out")      # a link out of the folder: never followed
    os.chmod(f"{T}/site/sub", 0o700)
    subprocess.run(["chown", "-R", f"{U1}:{U1}", T], check=True)
    host_owner = os.stat("/etc/hostname").st_uid
    host_mode = os.stat("/etc/hostname").st_mode & 0o7777
    subprocess.run(["groupadd", "-f", "apowngrp"], check=True)
    subprocess.run(["usermod", "-aG", "apowngrp", U1], check=True)
    c1 = connect(U1)                                       # again, so the new group counts

    r = cl.get("/api/fs/owners", params=Q).json()
    names = [u["name"] for u in r["users"]]
    check(names[0] == "root" and U1 in names and "apowngrp" in [g["name"] for g in r["groups"]] and r["sudo"] is False, "the users and groups")
    r = cl.get("/api/fs/ownership", params={**Q, "path": f"{T}/site"})
    j = r.json()
    check(r.status_code == 200 and (j["files"], j["folders"], j["links"]) == (2, 2, 1) and j["owners"] == [{"owner": U1, "group": U1, "count": 5}] and not j["more"],
          f"the preview: {r.status_code} {j}")
    check(cl.get("/api/fs/ownership", params={**Q, "path": "/etc"}).json()["system"] is True, "a system folder says so")
    r = cl.post("/api/fs/chown", params=Q, json={"path": f"{T}/one.txt", "owner": U2})
    check(r.status_code == 403 and "needs sudo" in r.json()["detail"], f"without sudo, another owner: refused, with a hint: {r.status_code} {r.text[:200]}")
    r = cl.post("/api/fs/chown", params=Q, json={"path": f"{T}/one.txt", "group": "apowngrp"})
    import grp as g_
    check(r.status_code == 200 and g_.getgrgid(os.stat(f"{T}/one.txt").st_gid).gr_name == "apowngrp", f"without sudo, one of its own groups: {r.status_code} {r.text[:200]}")
    for bad, why in (({"path": f"{T}/one.txt"}, "nothing to change"), ({"path": f"{T}/one.txt", "owner": "nobody-xyz"}, "no such user"),
                     ({"path": "/etc", "owner": "root", "recursive": True}, "a system folder"), ({"path": "/", "owner": "root"}, "/ itself")):
        r = cl.post("/api/fs/chown", params=Q, json=bad)
        check(r.status_code in (400, 422), f"refused: {why}: {r.status_code}")

    cl.post("/api/fs/sudo", params=Q, json={"on": True, "password": PW[U1]})
    r = cl.post("/api/fs/chown", params=Q, json={"path": f"{T}/one.txt", "owner": U2, "group": U2})
    st = os.stat(f"{T}/one.txt")
    check(r.status_code == 200 and pwd.getpwuid(st.st_uid).pw_name == U2 and g_.getgrgid(st.st_gid).gr_name == U2, f"with sudo, one file: {r.status_code} {r.text[:200]}")
    r = cl.post("/api/fs/chown", params=Q, json={"path": f"{T}/site", "owner": "root", "group": "apowngrp", "recursive": True})
    owners = {pwd.getpwuid(os.lstat(p).st_uid).pw_name + ":" + g_.getgrgid(os.lstat(p).st_gid).gr_name
              for p in (f"{T}/site", f"{T}/site/a.txt", f"{T}/site/sub", f"{T}/site/sub/b.txt", f"{T}/site/link-out")}
    check(r.status_code == 200 and owners == {"root:apowngrp"}, f"with sudo, a folder and everything in it, the link itself too: {r.status_code} {owners}")
    check(os.stat("/etc/hostname").st_uid == host_owner, "what the link points to is untouched")
    r = cl.get("/api/fs/ownership", params={**Q, "path": f"{T}/site"})
    check(r.json()["owners"] == [{"owner": "root", "group": "apowngrp", "count": 5}], "the preview says so now")

    r = cl.post("/api/fs/chmod", params=Q, json={"path": f"{T}/site", "mode": "750", "recursive": True})
    check(r.status_code == 400 and "files inside" in r.json()["detail"], "everything inside needs the files' mode too")
    r = cl.post("/api/fs/chmod", params=Q, json={"path": f"{T}/site", "mode": "750", "recursive": True, "file_mode": "640"})
    modes = {p: os.lstat(p).st_mode & 0o7777 for p in (f"{T}/site", f"{T}/site/sub", f"{T}/site/a.txt", f"{T}/site/sub/b.txt")}
    check(r.status_code == 200 and modes == {f"{T}/site": 0o750, f"{T}/site/sub": 0o750, f"{T}/site/a.txt": 0o640, f"{T}/site/sub/b.txt": 0o640},
          f"folders one mode, files another: {r.status_code} {r.text[:200]} {[oct(v) for v in modes.values()]}")
    check(os.stat("/etc/hostname").st_mode & 0o7777 == host_mode, "a link's target is left alone")
    r = cl.post("/api/fs/chmod", params=Q, json={"path": "/usr", "mode": "755", "recursive": True, "file_mode": "644"})
    check(r.status_code == 400 and "break" in r.json()["detail"], "a system folder: refused")
    r = cl.post("/api/fs/chmod", params=Q, json={"path": f"{T}/one.txt", "mode": "600"})
    check(r.status_code == 200 and os.stat(f"{T}/one.txt").st_mode & 0o7777 == 0o600, "one file, as before")
    check(any(a[2] == "fs_chown" and k.get("recursive") and k.get("target") == f"{U1} (sudo)" for a, k in logged), "the audit log has it, with (sudo)")
    check(any(a[2] == "fs_chmod" and k.get("recursive") and k.get("file_mode") == "640" for a, k in logged), "and the permissions")
    subprocess.run(["rm", "-rf", T])
    subprocess.run(["groupdel", "apowngrp"])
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
