"""7.9.113: earlier versions of a system file in the File manager's editor, against a real SSH server and the real sudo.

The copies 7.9.112 keeps before saves with sudo: listed newest first, compared with the file now (side by side, three lines
around each change), read back to restore, and restoring is an ordinary save (so the version it replaces is kept too).
Without sudo: refused. A made-up or path-like version: refused. Another file whose name starts the same: not mixed in.
It changes the machine, so it runs only as root with ADMINPANEL_SUDO_TEST=1; the quick checks run always."""
import os, shutil, socket, subprocess, sys, tempfile, time
os.environ.setdefault("ADMINPANEL_DATA", tempfile.mkdtemp())
sys.path.insert(0, os.getcwd())
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)

import fs as fs0
check(bool(fs0.STAMP_RE.match("20261229-070501")) and not fs0.STAMP_RE.match("../../etc") and not fs0.STAMP_RE.match("20261229-0705"), "version ids")
js, html = open("static/page/files.js").read(), open("static/files.html").read()
check('U("history"' in js and 'U("history/diff"' in js and 'U("history/copy"' in js and 'id="ehistbtn"' in html and "Restore this version" in html, "the editor has it")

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
    for p in ("/etc/ap-hist.conf", "/etc/ap-hist.conf.d"):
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
    def rd(path):
        return cl.get("/api/fs/read", params={**Q, "path": path}).json()
    def wr(path, text):
        return cl.put("/api/fs/write", params=Q, json={"path": path, "text": text, "version": rd(path)["version"]})
    shutil.rmtree(fs.BACKUPS, ignore_errors=True)
    f = "/etc/ap-hist.conf"
    other = "/etc/ap-hist.conf.d"                       # its name starts the same
    lines = [f"line {i}" for i in range(1, 41)]
    open(f, "w").write("\n".join(lines) + "\n")
    open(other, "w").write("other\n")
    r = cl.get("/api/fs/history", params={**Q, "path": f})
    check(r.status_code == 200 and r.json()["copies"] == [] and r.json()["sudo"] is False, f"without sudo: the account's own versions (none yet; 7.9.120): {r.status_code}")
    cl.post("/api/fs/sudo", params=Q, json={"on": True, "password": PW[U1]})
    r = cl.get("/api/fs/history", params={**Q, "path": f})
    check(r.status_code == 200 and r.json()["copies"] == [] and r.json()["keep"] == fs.KEEP_COPIES, f"none kept yet: {r.text[:200]}")
    v2 = lines[:]; v2[4] = "line 5 changed"
    check(wr(f, "\n".join(v2) + "\n").status_code == 200, "saved once")
    time.sleep(1.1)
    wr(other, "other changed\n")
    v3 = v2[:]; v3.insert(25, "a new line"); del v3[36]
    check(wr(f, "\n".join(v3) + "\n").status_code == 200, "saved twice")
    r = cl.get("/api/fs/history", params={**Q, "path": f})
    cps = r.json()["copies"]
    check(len(cps) == 2 and cps[0]["id"] > cps[1]["id"] and all(c["size"] > 0 for c in cps), f"two kept, newest first, the other file not mixed in: {cps}")
    first = cps[1]["id"]
    r = cl.get("/api/fs/history/diff", params={**Q, "path": f, "id": first})
    d = r.json()
    rows = [x for h in d["hunks"] for x in h]
    check(r.status_code == 200 and not d["same"] and d["added"] == 2 and d["removed"] == 2, f"the first version against now: {d.get('added')} {d.get('removed')}")
    chg = [x for x in rows if x["op"] == "chg"]
    check(any(x["a"] == "line 5" and x["b"] == "line 5 changed" and x["an"] == 5 and x["bn"] == 5 for x in chg), "a changed line, side by side")
    check(any(x["op"] in ("add", "chg") and x["b"] == "a new line" for x in rows) and any(x["op"] == "same" for x in rows), "an added line, and lines around")
    check(len(d["hunks"]) == 3 and rows[0]["an"] == 2 and sum(1 for x in rows if x["op"] == "same") < 25, f"apart changes, apart hunks, three lines around: {len(d['hunks'])}")
    r = cl.get("/api/fs/history/diff", params={**Q, "path": f, "id": cps[0]["id"]})
    check(r.json()["same"] is False, "the newest copy differs from now too (it is the version before the last save)")
    for bad, code in (("../../etc/shadow", 400), ("s20000101-000000", 404), ("20000101-000000", 400), ("", 400)):
        r = cl.get("/api/fs/history/copy", params={**Q, "path": f, "id": bad})
        check(r.status_code in (code, 422), f"version {bad!r}: refused: {r.status_code}")
    r = cl.get("/api/fs/history/copy", params={**Q, "path": f, "id": first})
    check(r.status_code == 200 and r.json()["text"] == "\n".join(lines) + "\n", "the first version's text")
    r = wr(f, r.json()["text"])                       # what Restore does
    check(r.status_code == 200 and open(f).read() == "\n".join(lines) + "\n" and r.json()["backup"], "restored by an ordinary save, the version it replaced kept")
    cps2 = cl.get("/api/fs/history", params={**Q, "path": f}).json()["copies"]
    check(len(cps2) == 3, f"three kept now: {len(cps2)}")
    check(cl.get("/api/fs/history/diff", params={**Q, "path": f, "id": first}).json()["same"] is True, "the first version is now the same as the file")
    check(any(a[2] == "fs_history_read" for a, k in logged), "reading a version is audited")
    os.remove(f); os.remove(other)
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
