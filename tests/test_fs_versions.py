"""7.9.120: versions of every file saved in the File manager's editor, against a real SSH server and the real sudo.

Without sudo the old version is kept in the account's own ~/.local/share/adminpanel-versions (0700, its own), so it can
list, compare (with the file now, or two versions with each other) and restore them itself; with sudo it goes to the
system place as in 7.9.112, and those are listed only with sudo. Another account can't see them. A kept version is never
kept again. The real part runs only as root with ADMINPANEL_SUDO_TEST=1; the quick checks always."""
import os, pwd, shutil, socket, subprocess, sys, tempfile, time
os.environ.setdefault("ADMINPANEL_DATA", tempfile.mkdtemp())
sys.path.insert(0, os.getcwd())
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)

import fs as fs0
check(bool(fs0.VID_RE.match("p20261230-070501")) and bool(fs0.VID_RE.match("s20261230-070501")) and not fs0.VID_RE.match("20261230-070501")
      and not fs0.VID_RE.match("x20261230-070501"), "version ids say where they are kept")
js = open("static/page/files.js").read()
check('"Versions\\u2026"' in js and "against" in js and "Compare with " in js, "the page has Versions and Compare with")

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
    subprocess.run(["/bin/sh", "-c", "rm -rf /tmp/ap-ver-*"])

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
    home = f"/home/{U1}"
    V = f"{home}/{fs.VERSIONS}"
    shutil.rmtree(V, ignore_errors=True); shutil.rmtree(fs.BACKUPS, ignore_errors=True)
    f = f"{home}/app.conf"
    open(f, "w").write("one\n"); shutil.chown(f, U1, U1)
    def rd(path, q=Q):
        return cl.get("/api/fs/read", params={**q, "path": path}).json()
    def wr(path, text, q=Q):
        return cl.put("/api/fs/write", params=q, json={"path": path, "text": text, "version": rd(path, q)["version"]})
    d = rd(f)
    check(d["backup"] is True and d["backups"] == V, f"reading says a version is kept, and where: {d.get('backups')}")
    for i, t in enumerate(("two\n", "three\n", "four\n")):
        r = wr(f, t)
        check(r.status_code == 200 and r.json()["backup"].startswith(V + "/"), f"save {i + 1}: the old version kept in the account's own folder")
        time.sleep(1.05)
    st = os.stat(V)
    check(st.st_uid == pwd.getpwnam(U1).pw_uid and (st.st_mode & 0o777) == 0o700, "the folder is the account's only")
    h = cl.get("/api/fs/history", params={**Q, "path": f}).json()
    ids = [x["id"] for x in h["copies"]]
    check(len(ids) == 3 and all(i.startswith("p") for i in ids) and all(x["where"] == "yours" for x in h["copies"]) and h["sudo"] is False,
          f"listed without sudo, newest first: {ids}")
    texts = [cl.get("/api/fs/history/copy", params={**Q, "path": f, "id": i}).json()["text"] for i in ids]
    check(texts == ["three\n", "two\n", "one\n"], f"each version's text: {texts}")
    d = cl.get("/api/fs/history/diff", params={**Q, "path": f, "id": ids[2], "against": ids[1]}).json()
    rows = [x for hk in d["hunks"] for x in hk]
    check(d["against"] == ids[1] and any(x["a"] == "one" and x["b"] == "two" for x in rows), "two versions compared with each other")
    d = cl.get("/api/fs/history/diff", params={**Q, "path": f, "id": ids[2]}).json()
    check(any(x["a"] == "one" and x["b"] == "four" for x in [x for hk in d["hunks"] for x in hk]), "or with the file now")
    r = wr(f, texts[2])                               # Restore: an ordinary save
    check(r.status_code == 200 and open(f).read() == "one\n" and len(cl.get("/api/fs/history", params={**Q, "path": f}).json()["copies"]) == 4,
          "restored, and the version it replaced kept too")
    kept = sorted(os.listdir(V))[0]
    r = wr(f"{V}/{kept}", "edited a kept version\n")
    check(r.status_code == 200 and r.json()["backup"] == "", "a kept version is not kept again")

    # with sudo: kept in the system place, listed only with sudo
    cl.post("/api/fs/sudo", params=Q, json={"on": True, "password": PW[U1]})
    time.sleep(1.05)
    r = wr(f, "five\n")
    check(r.status_code == 200 and r.json()["backup"].startswith(fs.BACKUPS + "/"), "with sudo: the system place")
    h = cl.get("/api/fs/history", params={**Q, "path": f}).json()
    check(h["copies"][0]["where"] == "system" and h["copies"][0]["id"].startswith("s") and any(x["where"] == "yours" for x in h["copies"]) and h["sudo"],
          f"with sudo both are listed, labelled: {[x['id'] for x in h['copies']]}")
    sid = h["copies"][0]["id"]
    check(cl.get("/api/fs/history/copy", params={**Q, "path": f, "id": sid}).json()["text"] == "one\n", "a version kept with sudo: read with sudo")
    cl.post("/api/fs/sudo", params=Q, json={"on": False})
    h = cl.get("/api/fs/history", params={**Q, "path": f}).json()
    check(all(x["where"] == "yours" for x in h["copies"]), "without sudo, only the account's own")
    r = cl.get("/api/fs/history/copy", params={**Q, "path": f, "id": sid})
    check(r.status_code == 404 and "need sudo" in r.json()["detail"], f"a sudo one without sudo: said: {r.status_code}")

    # another account can't see them
    connect(U2)
    shutil.copy(f, f"/tmp/ap-ver-{os.getpid()}"); shutil.chown(f"/tmp/ap-ver-{os.getpid()}", U2, U2)
    r = cl.get("/api/fs/list", params={"user": U2, "path": V})
    check(r.status_code in (403, 400, 404), f"another account can't list them: {r.status_code}")
    os.remove(f"/tmp/ap-ver-{os.getpid()}")

    # pruning
    CONN["c"] = c1
    fs.KEEP_COPIES = 3
    for i in range(4):
        time.sleep(1.05)
        wr(f, f"prune {i}\n")
    n = len([x for x in os.listdir(V) if x.startswith(f.lstrip("/").replace("/", "%") + ".")])
    check(n == 3, f"the last KEEP_COPIES kept: {n}")
    fs.KEEP_COPIES = 10
    shutil.rmtree(fs.BACKUPS, ignore_errors=True)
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
