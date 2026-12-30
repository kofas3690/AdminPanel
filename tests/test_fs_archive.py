"""7.9.119: Compress and Extract in the File manager, against a real SSH server and the server's own python3 (and sudo).

Compress: a .zip or .tar.gz of chosen items, never over a file, links left out of a zip (said) and kept in a tar.gz.
Extract: what is inside first; always into a new folder, never over anything; refused for entries that would land outside
it (../, absolute names), device files and links pointing out of it, and for files that are not zip or tar; the files
belong to the account that extracted them. The real part runs only as root with ADMINPANEL_SUDO_TEST=1; the quick checks
always."""
import os, pwd, shutil, socket, subprocess, sys, tempfile, time
os.environ.setdefault("ADMINPANEL_DATA", tempfile.mkdtemp())
sys.path.insert(0, os.getcwd())
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)

import fs as fs0
check(fs0._stem("site.tar.gz") == "site" and fs0._stem("a.zip") == "a" and fs0._stem("x.tgz") == "x" and fs0._stem("readme") == "readme files", "a folder name from the archive's")
check("def extract" in fs0.ARCHIVER and "data_filter" in fs0.ARCHIVER, "the archiver is sent as it is")
js, html = open("static/page/files.js").read(), open("static/files.html").read()
check('post("compress"' in js and 'post("extract"' in js and 'U("archive"' in js and 'id="zipdlg"' in html and 'id="unzipdlg"' in html, "the page has it")
check("archiver" in open("packaging/build.sh").read(), "it is packaged")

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
    subprocess.run(["/bin/sh", "-c", "rm -rf /srv/ap-arc-* /tmp/ap-evil-abs.txt /srv/evil.txt /srv/zip-evil.txt"])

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
    import io, tarfile, zipfile
    T = f"/srv/ap-arc-{os.getpid()}"
    def mk(rel, data):
        p = f"{T}/{rel}"
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, "wb").write(data.encode() if isinstance(data, str) else data)
    mk("site/index.html", "<h1>hi</h1>\n"); mk("site/css/a b.css", "body{}\n"); mk("notes.txt", "notes\n")
    os.chmod(f"{T}/site/index.html", 0o640)
    os.symlink("/etc/passwd", f"{T}/site/passwd-link")
    subprocess.run(["chown", "-hR", f"{U1}:{U1}", T], check=True)
    def post(op, body):
        r = cl.post(f"/api/fs/{op}", params=Q, json=body)
        return r.status_code, r.json()
    code, j = post("compress", {"path": T, "names": ["site", "notes.txt"], "name": "backup", "format": "zip"})
    check(code == 200 and j["path"] == f"{T}/backup.zip" and j["files"] == 3 and j["skipped_links"] == 1, f"a zip; the link left out, said: {j}")
    check(os.stat(f"{T}/backup.zip").st_uid == pwd.getpwnam(U1).pw_uid, "the archive is the account's")
    with zipfile.ZipFile(f"{T}/backup.zip") as z:
        check(sorted(n for n in z.namelist() if not n.endswith("/")) == ["notes.txt", "site/css/a b.css", "site/index.html"], f"what is in it: {z.namelist()}")
    code, j = post("compress", {"path": T, "names": ["site"], "name": "backup.zip", "format": "zip"})
    check(code == 400 and "there already" in j["detail"], "never over a file")
    code, j = post("compress", {"path": T, "names": ["site"], "name": "site", "format": "tar.gz"})
    check(code == 200 and j["path"] == f"{T}/site.tar.gz", f"a tar.gz: {j}")
    with tarfile.open(f"{T}/site.tar.gz") as t:
        m = {x.name: x for x in t}
    check(m["site/passwd-link"].issym() and m["site/index.html"].mode & 0o777 == 0o640, "links and permissions kept in a tar.gz")
    for bad, why in (({"names": ["../etc"]}, "a name with /"), ({"names": ["nope"]}, "a name not there"), ({"names": ["site"], "name": "a/b"}, "a / in the archive name")):
        b = {"path": T, "names": ["site"], "name": "x", "format": "zip", **bad}
        code, j = post("compress", b)
        check(code == 400, f"refused: {why}: {code}")

    code, j = (lambda r: (r.status_code, r.json()))(cl.get("/api/fs/archive", params={**Q, "path": f"{T}/backup.zip"}))
    check(code == 200 and j["format"] == "zip" and j["files"] == 3 and j["top"] == ["notes.txt", "site"] and j["suggest"] == "backup" and j["unsafe_count"] == 0, f"what is inside: {j}")
    code, j = post("extract", {"path": f"{T}/backup.zip", "folder": "restored"})
    check(code == 200 and open(f"{T}/restored/site/css/a b.css").read() == "body{}\n" and os.stat(f"{T}/restored/site/index.html").st_uid == pwd.getpwnam(U1).pw_uid,
          f"extracted into a new folder, the account's: {j}")
    code, j = post("extract", {"path": f"{T}/backup.zip", "folder": "restored"})
    check(code == 400 and "there already" in j["detail"], "never into a folder that is there")
    code, j = post("extract", {"path": f"{T}/backup.zip", "folder": "../escape"})
    check(code == 400, "a folder name with /: refused")

    def tar(name, members):
        buf = f"{T}/{name}"
        with tarfile.open(buf, "w") as t:
            for ti, data in members:
                t.addfile(ti, io.BytesIO(data) if data is not None else None)
        shutil.chown(buf, U1, U1)
        return buf
    def ti(name, **k):
        x = tarfile.TarInfo(name)
        for a, v in k.items():
            setattr(x, a, v)
        return x
    evil = [("dotdot.tar", [(ti("../../evil.txt", size=1), b"x")]), ("abs.tar", [(ti("/tmp/ap-evil-abs.txt", size=1), b"x")]),
            ("link.tar", [(ti("out", type=tarfile.SYMTYPE, linkname="/etc"), None), (ti("out/passwd", size=1), b"x")]),
            ("dev.tar", [(ti("null", type=tarfile.CHRTYPE, devmajor=1, devminor=3), None)])]
    for name, members in evil:
        tar(name, members)
        j = cl.get("/api/fs/archive", params={**Q, "path": f"{T}/{name}"}).json()
        code, j2 = post("extract", {"path": f"{T}/{name}", "folder": name + "-out"})
        check(j["unsafe_count"] >= 1 and code == 400 and not os.path.exists(f"{T}/{name}-out"), f"{name}: shown as unsafe, not extracted: {j2.get('detail', '')[:80]}")
    check(not os.path.exists("/tmp/ap-evil-abs.txt") and not os.path.exists("/srv/evil.txt"), "nothing written outside")
    z = f"{T}/evil.zip"
    with zipfile.ZipFile(z, "w") as zz:
        zz.writestr("../../zip-evil.txt", "x")
    shutil.chown(z, U1, U1)
    code, j = post("extract", {"path": z, "folder": "zipout"})
    check(code == 400 and not os.path.exists("/srv/zip-evil.txt"), "a zip with ../: not extracted")
    mk("fake.zip", "this is not an archive"); shutil.chown(f"{T}/fake.zip", U1, U1)
    r = cl.get("/api/fs/archive", params={**Q, "path": f"{T}/fake.zip"})
    check(r.status_code == 400 and "not a zip or tar" in r.json()["detail"], "not an archive: said")
    good = tar("good.tar", [(ti("dir", type=tarfile.DIRTYPE, mode=0o755), None), (ti("dir/run.sh", size=3, mode=0o4755), b"hi\n"),
                            (ti("dir/link", type=tarfile.SYMTYPE, linkname="run.sh"), None)])
    code, j = post("extract", {"path": good, "folder": "good"})
    st = os.lstat(f"{T}/good/dir/run.sh")
    check(code == 200 and not (st.st_mode & 0o4000) and os.path.islink(f"{T}/good/dir/link"), f"set-user-id dropped, a link inside kept: {code} {oct(st.st_mode)}")
    # with sudo: a root-only archive
    subprocess.run(["chown", "root:root", f"{T}/site.tar.gz"]); os.chmod(f"{T}/site.tar.gz", 0o600)
    r = cl.get("/api/fs/archive", params={**Q, "path": f"{T}/site.tar.gz"})
    check(r.status_code == 400, "a root-only archive: not readable without sudo")
    cl.post("/api/fs/sudo", params=Q, json={"on": True, "password": PW[U1]})
    r = cl.get("/api/fs/archive", params={**Q, "path": f"{T}/site.tar.gz"})
    check(r.status_code == 200 and r.json()["files"] == 2, "with sudo it is")
    check(sum(1 for a, k in logged if a[2] in ("fs_compress", "fs_extract")) >= 4, "audited")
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
