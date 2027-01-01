"""7.9.134: two files side by side, against a real SSH server, the real sudo and the real nginx -t.

Every change is found and can be copied either way, alone or together; line endings are told apart from text and kept;
nothing is written before Save; a file changed since is left alone; the old version is kept, and Undo puts it back. The
real part runs only as root with ADMINPANEL_SUDO_TEST=1; the quick checks always."""
import os, random, shutil, socket, subprocess, sys, tempfile, time
os.environ.setdefault("ADMINPANEL_DATA", tempfile.mkdtemp())
sys.path.insert(0, os.getcwd())
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)

import comparer as C
lines = lambda t: [x for x, _ in C.split(t)]
def diff(a, b, space=False): return C.changes(C.split(a), C.split(b), space)
def copy(a, b, which, to="b", space=False):
    x, y, d = C.split(a), C.split(b), diff(a, b, space)
    w = set(range(len(d))) if which == "all" else set(which)
    return C.take(y, x, d, w, True) if to == "b" else C.take(x, y, d, w, False)
A, B = "one\ntwo\nthree\nfour\nfive\n", "one\n2\nthree\nfive\nsix\n"
check(diff(A, B) == [(1, 2, 1, 2), (3, 4, 3, 3), (5, 5, 4, 5)], "a changed line, one gone, one new")
check(copy(A, B, [1]) == "one\n2\nthree\nfour\nfive\nsix\n" and copy(A, B, [0, 2], "a") == "one\n2\nthree\nfour\nfive\nsix\n" and copy(A, B, "all") == A and copy(A, B, "all", "a") == B, "one, some or all, either way")
W = A.replace("\n", "\r\n")
check(diff(W, A) == [] and copy(W, B, [1]) == "one\n2\nthree\nfour\nfive\nsix\n" and copy(A, B.replace("\n", "\r\n"), [1]) == "one\r\n2\r\nthree\r\nfour\r\nfive\r\nsix\r\n", "line endings are no change, and copied lines get those of the file they go to")
check(copy("a\nb\nc", "a\nb", "all") == "a\nb\nc" and copy("a\nb\n", "a", "all") == "a\nb\n" and copy("x\na", "a", "all") == "x\na" and copy("", "a\n", "all") == "", "a last line with no line break never runs into the next")
check(diff("a  b\n c\n", "a b\nc \n", True) == [] and len(diff("a  b\n", "a b\n")) == 1 and len(diff("ab\n", "a b\n", True)) == 1, "ignoring spaces, but not where there was none")
random.seed(5); bad = 0
for _ in range(3000):
    x, y = ("".join(random.choice("ab c") + "\n" for _ in range(random.randint(0, 9))) for _ in "xy")
    d = diff(x, y); g, n = C.rows_of(C.split(x), C.split(y), d)
    an = [r["an"] for h in g for r in h if r["an"]]; bn = [r["bn"] for h in g for r in h if r["bn"]]
    bad += copy(x, y, "all") != x or copy(x, y, "all", "a") != y or copy(x, y, []) != y or an != sorted(set(an)) or bn != sorted(set(bn)) or {r["n"] for h in g for r in h} - {None} != set(range(len(d)))
check(not bad, f"3000 random pairs: all copied makes them the same, no line shown twice ({bad})")
t0 = time.time(); diff("\n" * 260000, "x\n" + "\n" * 120000 + "y\n"); diff("a\nb\n" * 60000, "b\na\n" * 60000); check(time.time() - t0 < 5, "odd large files take no minutes")
x = C.split("a\n" * 5000); y = C.split("".join(f"{i}\n" for i in range(5000))); g, n = C.rows_of(x, y, C.changes(x, y, False)); check(n == 0 and len(g) == 0, "a change too large to show is counted, not shown")
js, html = open("static/page/files.js").read(), open("static/files.html").read()
check('cmpPost("/save"' in js and 'id="cmpdlg"' in html and 'id="bcmp"' in html and " comparer " in open("packaging/build.sh").read(), "the page has it; packaged")

SSHD = shutil.which("sshd") or next((p for p in ("/usr/sbin/sshd", "/usr/bin/sshd") if os.path.exists(p)), "")
if os.getuid() != 0 or os.environ.get("ADMINPANEL_SUDO_TEST") != "1" or not SSHD or not shutil.which("sudo") or not shutil.which("useradd") or not shutil.which("nginx"):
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
    subprocess.run(["/bin/sh", "-c", "rm -rf /etc/nginx/conf.d/zz-ap-cmp*"])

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
    import replacer, comparer
    app.include_router(replacer.router); app.include_router(comparer.router)
    comparer.audit = lambda *a, **k: logged.append((a, k))
    replacer.audit = lambda *a, **k: logged.append((a, k))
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

    connect(U1)
    Q = {"user": U1}; H = f"/home/{U1}"; D = f"{H}/site"; os.makedirs(D)
    def put(n, t, mode=0o640):
        p = n if n.startswith("/") else f"{D}/{n}"
        open(p, "wb").write(t if isinstance(t, bytes) else t.encode()); os.chmod(p, mode)
        if p.startswith(H): subprocess.run(["chown", "-R", f"{U1}:{U1}", H], check=True)
        return p
    R = lambda p: open(p, "rb").read().decode()
    def post(what="", **k):
        r = cl.post("/api/fs/compare" + what, params=Q, json=k); return r.status_code, r.json()
    a, b = put("a é.conf", A), put("b.conf", B)
    code, d = post(a=a, b=b)
    check(code == 200 and d["count"] == d["shown"] == 3 and not d["same"] and (d["only_a"], d["only_b"]) == (2, 2) and d["a"]["lines"] == 5 and not d["a"]["crlf"] and d["b"]["ended"], f"compared: {d}")
    check([(r["n"], r["op"], r["a"], r["b"]) for r in d["groups"][0]][:3] == [(None, "same", "one", "one"), (0, "chg", "two", "2"), (None, "same", "three", "three")], "the rows")
    V = dict(a=a, b=b, version_a=d["a"]["version"], version_b=d["b"]["version"])
    check(R(a) == A and R(b) == B, "nothing written by comparing")
    for k, w in (({}, "nothing marked"), ({"to_a": [1], "to_b": [1]}, "one change both ways"), ({"to_b": [3]}, "no such change"), ({"to_b": [-1]}, "a negative one")):
        check(post("/save", **V, **k)[0] == 400, f"refused: {w}")
    check(R(a) == A and R(b) == B and not os.path.exists(f"{H}/.local"), "and nothing written")
    time.sleep(1.1); put("b.conf", B + "x\n"); code, r = post("/save", **V, to_b=[0]); check(code == 409 and R(b) == B + "x\n", f"changed since: {code}"); put("b.conf", B)
    _, d = post(a=a, b=b); V = dict(a=a, b=b, version_a=d["a"]["version"], version_b=d["b"]["version"])
    code, r = post("/save", **V, to_a=[2], to_b=[0, 1]); res = {x["path"]: x for x in r["results"]}
    check(code == 200 and res[a]["ok"] and res[b]["ok"] and R(a) == A + "six\n" and R(b) == A + "six\n", f"both ways at once: {r}")
    check(oct(os.stat(b).st_mode & 0o777) == "0o640" and {x for x in os.listdir(f"{H}/.local/share/adminpanel-versions")} and post(a=a, b=b)[1]["same"] is True, "now the same; permissions as before; old versions kept")
    u = cl.post("/api/fs/replace/undo", params=Q, json={"files": [{"path": x["path"], "version": x["version"], "id": x["id"]} for x in res.values()]})
    check(u.status_code == 200 and all(x["ok"] for x in u.json()["results"]) and R(a) == A and R(b) == B, f"Undo: {u.text}")
    # what can't be compared, or written
    put("bin", b"a\0b"); put("big", "x" * 270000); os.symlink(a, f"{D}/link"); no = put("no", "x\n", 0o000); os.chown(no, 0, 0)
    for p, w in ((f"{D}/bin", "Not UTF-8"), (f"{D}/big", "256 KB"), (f"{D}/gone", "Not there"), (D, "regular"), (f"{D}/link", "same file"), (no, "No permission")):
        code, r = post(a=a, b=p); check(code == 400 and w in r["detail"], f"{w}: {code} {r}")
    ro = put("/etc/nginx/conf.d/zz-ap-cmp1.conf", "# one\nserver { listen 127.0.0.1:18081; server_name a; }\n", 0o644)
    good = put("g.conf", "# 1\nserver { listen 127.0.0.1:18081; server_name b; }\n"); bad_ = put("x.conf", "# 1\nserver { listen oops; }\n")
    def go(x, y, to="to_b", **k):
        _, d = post(a=x, b=y); return post("/save", a=x, b=y, version_a=d["a"]["version"], version_b=d["b"]["version"], **{to: list(range(d["count"]))}, **k)
    was = R(ro); code, r = go(good, ro)
    check(code == 200 and not r["results"][0]["ok"] and R(ro) == was, f"a file it may not write: {r}")
    # with sudo: checked, put back, forced, reload offered
    check(cl.post("/api/fs/sudo", params=Q, json={"on": True, "password": PW[U1]}).status_code == 200, "sudo on")
    code, r = go(bad_, ro); x = r["results"][0]
    check(not x["ok"] and x["force"] and "nginx" in x["check"] and x["output"] and R(ro) == was, f"nginx -t fails: put back: {x}")
    code, r = go(good, ro); x = r["results"][0]
    check(x["ok"] and x["reload"] and x["reload"]["name"] == "nginx" and R(ro) == R(good) and os.stat(ro).st_uid == 0 and x["id"][0] == "s", f"a good one: saved, and Reload offered: {x}")
    code, d = post(a=good, b=no); check(code == 200, "with sudo, a file the account can't read")
    acts = [x[0][2] for x in logged]
    check({"fs_compare", "fs_compare_save"} <= set(acts) and "server_name" not in str([x for x in logged if x[0][2].startswith("fs_compare")]), "in the audit log, without the text")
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
