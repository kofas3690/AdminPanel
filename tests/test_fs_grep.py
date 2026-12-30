"""7.9.118: searching inside files with Find, against a real SSH server, the real find, xargs and grep (and sudo).

The text as it is (never a pattern: dots, stars, quotes and $ are just characters), any case unless Match case; files only;
binary files and files over 10 MB skipped; at most 5 lines a file; with the name, size and age filters too; folders it may
not read counted, and searched with sudo; odd file names (colons, spaces) whole; the editor can open at a line. The real
part runs only as root with ADMINPANEL_SUDO_TEST=1; the quick checks always."""
import os, shutil, socket, subprocess, sys, tempfile, time
os.environ.setdefault("ADMINPANEL_DATA", tempfile.mkdtemp())
sys.path.insert(0, os.getcwd())
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)

import fs as fs0
a = fs0.find_argv("/srv/x", fs0.FindBody(path="/srv/x", contains="abc"))
check(a[-1] == "-print0" and ["-type", "f"] == a[a.index("-type"):a.index("-type") + 2] and f"-{fs0.GREP_MAX_FILE + 1}c" in a, "files only, not the very big ones")
js, ed, html = open("static/page/files.js").read(), open("static/page/editor.js").read(), open("static/files.html").read()
check('id="fcontains"' in html and 'id="fcase"' in html and "drawGrep(d" in js and "ED.goLine(line)" in js and "goLine," in ed, "the page and the editor have it")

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
    subprocess.run(["/bin/sh", "-c", "rm -rf /srv/ap-grep-*"])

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
    T = f"/srv/ap-grep-{os.getpid()}"
    def mk(rel, data):
        p = f"{T}/{rel}"
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, "wb").write(data if isinstance(data, bytes) else data.encode())
    mk("conf/site.conf", "server {\n  listen 80;\n  server_name Example.COM;\n  # see example.com docs\n}\n")
    mk("conf/other.conf", "nothing here\n")
    mk("notes/a: b.txt", "line one\nprice is $5.00 (it's *cheap*)\n")
    mk("many.txt", "".join(f"needle {i}\n" for i in range(20)))
    mk("bin/blob.bin", b"\x00\x01needle\x00\x02" * 10)
    mk(".hidden/h.txt", "needle hidden\n")
    with open(f"{T}/huge.log", "wb") as f:
        f.write(b"x" * (fs.GREP_MAX_FILE + 10) + b"\nneedle\n")
    mk("locked/secret.txt", "needle locked\n")
    subprocess.run(["chown", "-R", f"{U1}:{U1}", T], check=True)
    subprocess.run(["chown", "-R", "root:root", f"{T}/locked"], check=True); os.chmod(f"{T}/locked", 0o700)
    def g(**k):
        r = cl.post("/api/fs/find", params=Q, json={"path": T, **k})
        return r.status_code, r.json()
    code, j = g(contains="example.com")
    x = {i["name"]: i for i in j["items"]}
    check(code == 200 and set(x) == {"site.conf"} and [m["line"] for m in x["site.conf"]["matches"]] == [3, 4], f"any case, two lines: {j.get('items')}")
    check(x["site.conf"]["matches"][0]["text"] == "  server_name Example.COM;" and x["site.conf"]["dir"] == f"{T}/conf", "the line as it is")
    _, j = g(contains="example.com", match_case=True)
    check([m["line"] for i in j["items"] for m in i["matches"]] == [4], "Match case")
    _, j = g(contains="$5.00 (it's *cheap*)")
    check([i["name"] for i in j["items"]] == ["a: b.txt"] and j["items"][0]["matches"][0]["line"] == 2, f"the text as it is, odd name whole: {j['items']}")
    _, j = g(contains="needle")
    x = {i["name"]: i for i in j["items"]}
    check(set(x) == {"many.txt"} and len(x["many.txt"]["matches"]) == fs.GREP_PER_FILE and j["per_file"] == fs.GREP_PER_FILE,
          f"binary, huge, hidden and locked skipped; at most 5 lines a file: {sorted(x)}")
    check(j["denied"] >= 1, f"the locked folder counted: {j['denied']}")
    _, j = g(contains="needle", hidden=True)
    check({i["name"] for i in j["items"]} == {"many.txt", "h.txt"}, "hidden too, when asked")
    _, j = g(contains="needle", name="*.conf")
    check(j["items"] == [], "with the name filter")
    _, j = g(contains="nothing at all here 12345")
    check(j["items"] == [] and j["matches"] == 0, "not found")
    code, j = g(contains="a", kind="dir")
    check(code == 400, "folders: refused")
    code, j = g(contains="two\nlines")
    check(code == 400, "two lines: refused")
    cl.post("/api/fs/sudo", params=Q, json={"on": True, "password": PW[U1]})
    _, j = g(contains="needle locked")
    check([i["name"] for i in j["items"]] == ["secret.txt"] and j["denied"] == 0, "with sudo, the locked folder too")
    check(any(a[2] == "fs_find" and "contains" in k for a, k in logged), "audited (the length of the text, not the text)")
    check(not any("needle" in str(k.get("contains", "")) for a, k in logged), "the text itself is not in the audit log")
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
