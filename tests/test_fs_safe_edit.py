"""7.9.112: editing as root, safely, against a real SSH server, the real sudo and the real checkers (visudo, nginx -t,
sshd -t, findmnt --verify).

With sudo on: saving a file that is not the account's own keeps a copy of the old version in /var/backups/adminpanel-edits
(root's, 0700; the last 10 per file); reading such a file says what saving will do. A broken sudoers file is never saved
(not even when asked), a broken sshd_config or fstab is not saved, and a broken nginx file is put back after nginx -t; Save
anyway works except for sudoers. A check that already failed before does not block a save; a checker that is not
installed is said. Without sudo nothing changes. It changes the machine, so it runs only as root with
ADMINPANEL_SUDO_TEST=1 (in a throwaway container or VM); the quick checks run always."""
import os, shutil, socket, subprocess, sys, tempfile, time
os.environ.setdefault("ADMINPANEL_DATA", tempfile.mkdtemp())
sys.path.insert(0, os.getcwd())
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)

import fs as fs0
check(fs0.checker("/etc/sudoers")[1] == "visudo -c" and fs0.checker("/etc/sudoers.d/x")[0] == "pre", "sudoers: checked first")
check(fs0.checker("/etc/nginx/sites-available/default")[:2] == ("post", "nginx -t") and fs0.checker("/etc/ssh/sshd_config")[0] == "pre"
      and fs0.checker("/etc/ssh/sshd_config.d/a.conf")[0] == "post" and fs0.checker("/etc/fstab")[1] == "findmnt --verify", "the others")
check(fs0.checker("/etc/hosts") is None and fs0.checker("/home/x/nginx.conf") is None, "other files: no check")
check(fs0._fstab_errors("0 parse errors, 2 errors, 1 warning") == 2 and fs0._fstab_errors("1 parse error, 0 errors, 0 warnings") == 1, "fstab errors counted")
js = open("static/page/files.js").read()
check("Save anyway" in open("static/files.html").read() and "force: force === true" in js and "d.backups" in js, "the editor has it")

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
    for p in ("/etc/ap-safe-test.conf", "/etc/sudoers.d/zz-ap-safe", "/etc/nginx/conf.d/zz-ap-safe.conf", "/etc/nginx/conf.d/zz-ap-safe2.conf"):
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
        r = cl.get("/api/fs/read", params={**Q, "path": path})
        return r.json() if r.status_code == 200 else {"status": r.status_code, "text": r.text}
    def wr(path, text, force=False):
        v = rd(path)["version"]
        return cl.put("/api/fs/write", params=Q, json={"path": path, "text": text, "version": v, "force": force})
    saved = {}
    def keep(p):
        if os.path.exists(p) and p not in saved:
            saved[p] = (open(p, "rb").read(), os.stat(p))
    mine = f"/home/{U1}/notes.txt"
    open(mine, "w").write("one\n"); shutil.chown(mine, U1, U1)
    r = wr(mine, "two\n")
    check(r.status_code == 200 and r.json()["backup"].startswith(f"/home/{U1}/" + fs.VERSIONS + "/") and r.json()["checked"] == "",
          f"without sudo: not checked, the old version kept in the account's own folder (7.9.120): {r.text[:200]}")
    shutil.rmtree(fs.BACKUPS, ignore_errors=True)

    cl.post("/api/fs/sudo", params=Q, json={"on": True, "password": PW[U1]})
    r = wr(mine, "three\n")
    check(r.status_code == 200 and r.json()["backup"].startswith(fs.BACKUPS + "/"), "with sudo, its own file too: kept in the system place (7.9.120)")
    plain = "/etc/ap-safe-test.conf"
    open(plain, "w").write("old text\n")
    d = rd(plain)
    check(d["backup"] is True and d["check"] == "", f"reading a system file says a copy will be kept: {d.get('backup')}")
    r = wr(plain, "new text\n")
    b = r.json().get("backup", "")
    check(r.status_code == 200 and b.startswith(fs.BACKUPS + "/etc%ap-safe-test.conf.") and open(b).read() == "old text\n"
          and open(plain).read() == "new text\n", f"a system file: saved, the old version kept: {r.text[:200]}")
    st = os.stat(fs.BACKUPS)
    check(st.st_uid == 0 and (st.st_mode & 0o777) == 0o700 and (os.stat(b).st_mode & 0o077) == 0, "the copies are root's only")
    for i in range(12):
        wr(plain, f"text {i}\n")
        time.sleep(1.05)
    n = len([x for x in os.listdir(fs.BACKUPS) if x.startswith("etc%ap-safe-test.conf.")])
    check(n == fs.KEEP_COPIES, f"the last {fs.KEEP_COPIES} copies are kept: {n}")

    # sudoers: never saved broken, not even when asked
    sf = "/etc/sudoers.d/zz-ap-safe"
    open(sf, "w").write("# nothing yet\n"); os.chmod(sf, 0o440)
    check(rd(sf)["check"] == "visudo -c", "reading a sudoers file says it is checked")
    r = wr(sf, "this is not sudoers at all\n")
    j = r.json().get("detail", {})
    check(r.status_code == 422 and j.get("check") == "visudo -c" and j.get("force") is False and open(sf).read() == "# nothing yet\n",
          f"broken sudoers: not saved, the file unchanged: {r.status_code} {str(j)[:200]}")
    check(not [x for x in os.listdir("/etc/sudoers.d") if x.startswith(".panel-")], "no temporary file left behind")
    r = wr(sf, "this is not sudoers at all\n", force=True)
    check(r.status_code == 400 and open(sf).read() == "# nothing yet\n", "and not with Save anyway")
    r = wr(sf, f"{U2} ALL=(ALL) /usr/bin/true\n")
    check(r.status_code == 200 and r.json()["checked"] == "visudo -c" and (os.stat(sf).st_mode & 0o777) == 0o440, f"good sudoers: saved, still 440: {r.text[:200]}")
    check(cl.post("/api/fs/sudo", params=Q, json={"on": False}).status_code == 200 and
          cl.post("/api/fs/sudo", params=Q, json={"on": True, "password": PW[U1]}).status_code == 200, "sudo still works after")
    os.remove(sf)

    # sshd_config: checked as a file of its own first
    keep("/etc/ssh/sshd_config")
    good = open("/etc/ssh/sshd_config").read()
    r = wr("/etc/ssh/sshd_config", good + "\nNotAnOptionAtAll yes\n")
    check(r.status_code == 422 and r.json()["detail"]["check"] == "sshd -t" and open("/etc/ssh/sshd_config").read() == good, f"broken sshd_config: not saved: {r.status_code}")
    r = wr("/etc/ssh/sshd_config", good + "\n# a comment\n")
    check(r.status_code == 200 and r.json()["checked"] == "sshd -t", f"good sshd_config: saved: {r.text[:200]}")

    # nginx: checked with the change in place, put back when it fails
    keep("/etc/nginx/sites-enabled/default")
    if os.path.lexists("/etc/nginx/sites-enabled/default"):
        os.rename("/etc/nginx/sites-enabled/default", "/root/ap-nginx-default")     # its [::]:80 fails in a container
    ng = "/etc/nginx/conf.d/zz-ap-safe.conf"
    open(ng, "w").write("# empty\n")
    check(rd(ng)["check"] == "nginx -t" and rd(ng)["check_when"] == "post", "reading an nginx file says so")
    r = wr(ng, "server { listen 127.0.0.1:8099; this_is_not_a_directive; }\n")
    j = r.json().get("detail", {})
    check(r.status_code == 422 and j.get("check") == "nginx -t" and j.get("force") is True and "this_is_not_a_directive" in j.get("output", "")
          and open(ng).read() == "# empty\n" and j.get("version"), f"broken nginx: the old text put back: {r.status_code} {str(j)[:300]}")
    r = wr(ng, "server { listen 127.0.0.1:8099; return 204; }\n")
    check(r.status_code == 200 and r.json()["checked"] == "nginx -t", f"good nginx: saved: {r.text[:200]}")
    r = wr(ng, "server { broken_on_purpose; }\n", force=True)
    check(r.status_code == 200 and "broken_on_purpose" in open(ng).read() and "without its check" in r.json()["note"], f"Save anyway: saved: {r.text[:200]}")
    ng2 = "/etc/nginx/conf.d/zz-ap-safe2.conf"
    open(ng2, "w").write("# two\n")
    r = wr(ng2, "# two, changed\n")
    check(r.status_code == 200 and "already found a problem" in r.json()["note"] and r.json()["checked"] == "", f"already failing before: not blocked, said: {r.text[:200]}")
    os.remove(ng); os.remove(ng2)
    if os.path.lexists("/root/ap-nginx-default"):
        os.rename("/root/ap-nginx-default", "/etc/nginx/sites-enabled/default")

    # fstab: only more errors block
    keep("/etc/fstab")
    base = open("/etc/fstab").read()
    r = wr("/etc/fstab", base + "\n/dev/ap-nowhere /mnt/ap-nowhere ext4 defaults 0 2\n")
    check(r.status_code == 422 and r.json()["detail"]["check"] == "findmnt --verify" and open("/etc/fstab").read() == base, f"fstab with a new error: not saved: {r.status_code} {r.text[:200]}")
    r = wr("/etc/fstab", base + "# a comment\n")
    check(r.status_code == 200, f"fstab, no new error: saved: {r.status_code} {r.text[:200]}")

    # a checker that is not installed
    os.makedirs("/etc/httpd", exist_ok=True)
    hf = "/etc/httpd/ap-safe.conf"
    open(hf, "w").write("x\n")
    r = wr(hf, "y\n")
    check(r.status_code == 200 and "not on this server" in r.json()["note"], f"no httpd: saved, said: {r.text[:200]}")
    shutil.rmtree("/etc/httpd")
    check(any(a[2] == "fs_write" and k.get("check") == "visudo -c" for a, k in logged) and any(a[2] == "fs_write" and k.get("forced") for a, k in logged)
          and any(a[2] == "fs_write" and k.get("backup") for a, k in logged), "the audit log has the checks, copies and Save anyway")
    for p, (data, st0) in saved.items():
        open(p, "wb").write(data); os.chmod(p, st0.st_mode & 0o7777)
    saved.clear()
    os.remove(plain)
    shutil.rmtree(fs.BACKUPS, ignore_errors=True)
    sshd.kill()
finally:
    for p, (data, st0) in globals().get("saved", {}).items():
        open(p, "wb").write(data); os.chmod(p, st0.st_mode & 0o7777)
    if os.path.lexists("/root/ap-nginx-default") and not os.path.lexists("/etc/nginx/sites-enabled/default"):
        os.rename("/root/ap-nginx-default", "/etc/nginx/sites-enabled/default")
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
