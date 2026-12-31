"""7.9.129: the File manager on the phone, through the whole app: real sign-ins and paired phones, a real SSH server, the
real sudo.

Off until switched on; administrators on a full phone only, and /api/fs itself never; one phone's connection is no other's
and ends with the switch, the pairing and the role; passwords never in the idempotency table, the audit log or an answer;
and what it changes is the web's: versions, checks, the recycle bin. The real part runs only as root with
ADMINPANEL_SUDO_TEST=1; the quick checks always."""
import os, sys, tempfile
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, os.getcwd())
import json, shutil, socket, subprocess, time
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)
from fastapi.testclient import TestClient
from argon2 import PasswordHasher
import auth
ph = PasswordHasher(); sec = "JBSWY3DPEHPK3PXP"
auth.save_users({"boss": {"hash": ph.hash("Boss!pass123"), "totp": sec},
                 "boss2": {"hash": ph.hash("Boss2!pass123"), "totp": sec},
                 "ops": {"hash": ph.hash("Ops!pass1234"), "totp": sec, "role": "operator"},
                 "eye": {"hash": ph.hash("Eye!pass1234"), "totp": sec, "role": "viewer"}})
auth.check_totp = lambda u, s, c: c.isdigit() and len(c) == 6
import paneladmin, mobile
paneladmin.check_totp = auth.check_totp
os.system(f"openssl req -x509 -newkey rsa:2048 -nodes -keyout {d}/k.pem -out {d}/c.pem -days 2 -subj /CN=test 2>/dev/null")
mobile.CERT = __import__("pathlib").Path(d + "/c.pem")
from app import app
def web(u, p):
    c = TestClient(app, base_url="https://testserver", client=("203.0.113.7", 4444))
    r = c.post("/api/login", json={"username": u, "password": p, "code": "123456"}); assert r.status_code == 200, r.text; return c
def mk(c, pw, ro=False, name="Pixel"):
    j = c.post("/api/mobile/pair/start", json={"password": pw, "code": "123456", "name": name, "read_only": ro}).json()
    t = TestClient(app, base_url="https://testserver", client=("198.51.100.9", 5555)).post("/api/mobile/pair", json={"code": j["code"], "device": "Pixel 8"}).json()["token"]
    p = TestClient(app, base_url="https://testserver", client=("198.51.100.9", 5555)); p.headers.update({"Authorization": "Bearer " + t}); return p
import fixturesave
FIX = os.environ.get("FIXDIR", d + "/fix"); os.makedirs(FIX, exist_ok=True)
def save(name, r): fixturesave.save(FIX, name, r)
boss, boss2, ops, eye = web("boss", "Boss!pass123"), web("boss2", "Boss2!pass123"), web("ops", "Ops!pass1234"), web("eye", "Eye!pass1234")
a, a2, o, v = mk(boss, "Boss!pass123"), mk(boss2, "Boss2!pass123"), mk(ops, "Ops!pass1234"), mk(eye, "Eye!pass1234")
ro = mk(boss, "Boss!pass123", ro=True, name="Look only")
B = "/api/mobile/v1"
import mobilefiles as MF, fs
n = [0]
def K():
    n[0] += 1
    return {"Idempotency-Key": "files-key-%04d" % n[0]}
caps = lambda c: c.get(B + "/capabilities").json()["data"]

C = caps(a)
check(C["features"]["files"] is True and C["capabilities"]["files"] is False, "the panel has it, and it is off")
r = a.get(B + "/files/accounts"); save("files_off_79129", r)
check(r.status_code == 403, "off: refused")
for c in (a, ro, o):
    check(c.put("/api/fs/phones", json={"enabled": True}).status_code == 403 and c.get("/api/fs/phones").status_code == 403, "a phone can't switch it on")
for c in (ops, eye):
    check(c.put("/api/fs/phones", json={"enabled": True}).status_code == 403, "nor operators or viewers")
check(boss.get("/api/fs/phones").json() == {"enabled": False} and boss.put("/api/fs/phones", json={"enabled": True}).json() == {"enabled": True}, "an administrator on the web can")
check(caps(a)["capabilities"]["files"] is True and not any(caps(c)["capabilities"]["files"] for c in (ro, o, v)), "then: administrators' full phones only")
for c in (ro, o, v):
    check(c.get(B + "/files/accounts").status_code == 403 and c.post(B + "/files/connect", json={"account": "x", "password": "y"}).status_code == 403, "others are refused")
check(boss.get(B + "/files/accounts").status_code == 403, "a browser uses the web's own")
check(a.get("/api/fs/accounts").status_code == 403 and a.get("/api/fs/list?user=root&path=/").status_code == 403, "the web's File manager itself stays closed to phones")
r = a.get(B + "/files/list?account=nobody&path=/"); save("files_not_connected_79129", r)
check(r.status_code == 409 and r.json()["error"]["message"].endswith("Connect again."), "not connected: said so")
js, html = open("static/page/files.js").read(), open("static/files.html").read()
check('"/api/fs/phones"' in js and 'id="phonefiles"' in html and " mobilefiles " in open("packaging/build.sh").read(), "the page has the switch; packaged")

SSHD = shutil.which("sshd") or next((p for p in ("/usr/sbin/sshd", "/usr/bin/sshd") if os.path.exists(p)), "")
if os.getuid() != 0 or os.environ.get("ADMINPANEL_SUDO_TEST") != "1" or not SSHD or not shutil.which("sudo") or not shutil.which("useradd"):
    print("SKIP: needs root, sshd, sudo and ADMINPANEL_SUDO_TEST=1 (it adds accounts; run it in a throwaway machine)")
    if fails:
        print(f"{len(fails)} failed")
    raise SystemExit(1 if fails else 0)

import paramiko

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
    subprocess.run(["rm", "-f", "/etc/ap-phone-test.conf"])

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

    # fs.connect goes to port 22 of this machine; here, to the test's own server
    class Client(paramiko.SSHClient):
        def connect(self, host, port=22, **k):
            assert (host, port) == ("127.0.0.1", 22)
            return super().connect(host, port=PORT, **k)
    fs.paramiko.SSHClient = Client
    fs.KNOWN_HOSTS = __import__("pathlib").Path(W) / "known"
    fs.KNOWN_HOSTS.write_text(f"[127.0.0.1]:{PORT} " + " ".join(open(f"{W}/host.pub").read().split()[:2]) + "\n")
    HOME = f"/home/{U1}"
    def G(what, c=a, acc=U1, **q):
        return c.get(f"{B}/files/{what}", params={"account": acc, **q})
    def P(what, c=a, key=True, acc=U1, **k):
        return c.post(f"{B}/files/{what}", json={"account": acc, **k}, headers=K() if key else {})
    D = lambda r: r.json()["data"]
    r = P("connect", password="wrong"); save("files_wrong_password_79129", r)
    check(r.status_code == 403 and "left" in r.json()["error"]["message"], f"a wrong password: {r.json()['error']}")
    check(P("connect", acc="root", password="x").status_code == 403, "never root")
    r = P("connect", password=PW[U1]); save("files_connect_79129", r)
    check(r.status_code == 200 and D(r) == {"account": U1, "home": HOME}, f"connected: {r.text}")
    check([x["user"] for x in D(a.get(B + "/files/accounts"))["accounts"]] == [U1], "listed")
    check(D(a2.get(B + "/files/accounts"))["accounts"] == [] and G("list", c=a2, path="/").status_code == 409, "another phone has no part in it")
    check(boss.get("/api/fs/accounts").json() == [], "nor the web's session of the same person")

    os.makedirs(f"{HOME}/Zeta"); os.makedirs(f"{HOME}/alpha"); open(f"{HOME}/notes.txt", "w").write("one\ntwo\nthree\n"); open(f"{HOME}/.hidden", "w").close()
    open(f"{HOME}/bin.dat", "wb").write(b"a\0b"); open(f"{HOME}/big.log", "w").write("".join(f"line {i}\n" for i in range(60000)))
    os.symlink("/etc", f"{HOME}/conf"); subprocess.run(["chown", "-hR", f"{U1}:{U1}", HOME], check=True)
    r = G("list", path=HOME); save("files_list_79129", r); d = D(r)
    names = [x["name"] for x in d["items"]]
    check(names[:1] == ["alpha"] and names.index("Zeta") < names.index("big.log") and names.index("conf") < names.index("bin.dat") and ".hidden" in names and d["free"] > 0 and d["sudo"] is False, f"a folder: folders first: {names}")
    check([x["name"] for x in D(G("list", path=HOME, q="NOTE"))["items"]] == ["notes.txt"], "names that contain something")
    check(G("list", path="/root").status_code == 403, "what the account may not see stays closed")
    MF.PHONE_LIST = 2; d = D(G("list", path=HOME)); MF.PHONE_LIST = 1000
    check(len(d["items"]) == 2 and d["more"] and d["count"] > 2, "a large folder is cut, and says so")
    check(G("read", path=f"{HOME}/bin.dat").status_code == 415 and G("tail", path=f"{HOME}/bin.dat").status_code == 415, "not text")
    r = G("read", path=f"{HOME}/big.log"); save("files_too_large_79129", r); check(r.status_code == 413, "too large to edit")
    r = G("tail", path=f"{HOME}/big.log"); d = D(r)
    check(d["text"].endswith("line 59999\n") and d["text"].startswith("line ") and len(d["text"]) <= MF.TAIL and d["from"] > 0 and d["size"] == os.path.getsize(f"{HOME}/big.log"), "its end, from the start of a line")

    r = G("read", path=f"{HOME}/notes.txt"); save("files_read_79129", r); d = D(r)
    r = a.put(f"{B}/files/write", json={"account": U1, "path": f"{HOME}/notes.txt", "text": "one\n2\nthree\nfour\n", "version": d["version"]}); save("files_write_79129", r); w = D(r)
    check(w["saved"] and w["kept"] and w["reload"] is None and open(f"{HOME}/notes.txt").read() == "one\n2\nthree\nfour\n", f"saved: {w}")
    r = a.put(f"{B}/files/write", json={"account": U1, "path": f"{HOME}/notes.txt", "text": "x", "version": d["version"]}); save("files_write_changed_79129", r)
    check(r.status_code == 409 and "changed since" in r.json()["error"]["message"], "changed meanwhile: not written over")
    r = G("versions", path=f"{HOME}/notes.txt"); save("files_versions_79129", r); cp = D(r)["copies"]
    check(len(cp) == 1 and cp[0]["where"] == "yours", f"a version: {cp}")
    r = G("versions/diff", path=f"{HOME}/notes.txt", id=cp[0]["id"]); save("files_diff_79129", r)
    check(D(r)["lines"] == [[" ", "one"], ["-", "two"], ["+", "2"], [" ", "three"], ["+", "four"]], f"what changed: {D(r)['lines']}")
    check(D(G("versions/text", path=f"{HOME}/notes.txt", id=cp[0]["id"]))["text"] == "one\ntwo\nthree\n", "its text")
    check(G("versions/text", path=f"{HOME}/notes.txt", id="p20200101-000000").status_code == 404, "no such version")

    k = K(); j = {"account": U1, "path": f"{HOME}/new dir", "folder": True}
    r1, r2 = (a.post(f"{B}/files/new", json=j, headers=k) for _ in range(2))
    check(r1.status_code == r2.status_code == 200 and os.path.isdir(f"{HOME}/new dir"), "a new folder, made once for one key")
    check(P("new", path=f"{HOME}/new dir/f.txt").status_code == 200 and P("new", path=f"{HOME}/new dir/f.txt").status_code == 409, "a new file; not over one")
    check(P("new", key=False, path=f"{HOME}/q").status_code == 400, "a key is needed")
    r = P("rename", path=f"{HOME}/new dir/f.txt", name="g.txt")
    check(D(r)["path"] == f"{HOME}/new dir/g.txt" and P("rename", path=f"{HOME}/new dir/g.txt", name="../x").status_code == 400, "renamed; only within its folder")
    r = P("bin/put", paths=[f"{HOME}/new dir", f"{HOME}/notes.txt"]); save("files_bin_put_79129", r)
    check(len(D(r)["moved"]) == 2 and not os.path.exists(f"{HOME}/new dir") and D(r)["moved"][0]["store"] == "yours", f"to the bin: {D(r)}")
    r = G("bin"); save("files_bin_79129", r)
    check({x["path"] for x in D(r)["items"]} == {f"{HOME}/new dir", f"{HOME}/notes.txt"} and D(r)["days"] == 30, "listed")
    x = [x for x in D(r)["items"] if x["path"].endswith("notes.txt")][0]
    open(f"{HOME}/notes.txt", "w").write("other\n")
    it = [{q: x[q] for q in ("store", "bin", "name")}]
    r = P("bin/restore", items=it); save("files_bin_there_79129", r)
    check(D(r)["failed"][0]["there"] and open(f"{HOME}/notes.txt").read() == "other\n", "not over what is there now")
    check(D(P("bin/restore", items=it, rename=True))["restored"] == [f"{HOME}/notes (restored).txt"], "beside it")
    check(P("bin/put", paths=[HOME]).status_code == 400 and P("bin/put", paths=["/etc"]).status_code == 400, "never the home or a folder the server needs")

    # sudo
    r = P("sudo", on=True, password="nope"); check(r.status_code == 403, "sudo with a wrong password")
    r = P("sudo", on=True, password=PW[U1]); save("files_sudo_79129", r)
    check(D(r) == {"sudo": True, "sudo_left": 1800} and G("list", path="/root").status_code == 200, "sudo on")
    open("/etc/ap-phone-test.conf", "w").write("a\n")
    d = D(G("read", path="/etc/ap-phone-test.conf"))
    w = D(a.put(f"{B}/files/write", json={"account": U1, "path": "/etc/ap-phone-test.conf", "text": "b\n", "version": d["version"]}))
    check(w["saved"] and open("/etc/ap-phone-test.conf").read() == "b\n" and os.stat("/etc/ap-phone-test.conf").st_uid == 0, "a file of root's")
    before = open(SUDOERS).read()
    d = D(G("read", path=SUDOERS))
    r = a.put(f"{B}/files/write", json={"account": U1, "path": SUDOERS, "text": "nonsense here\n", "version": d["version"]}); save("files_check_79129", r); w = D(r)
    check(w["saved"] is False and w["check"] == "visudo -c" and w["force"] is False and w["output"] and open(SUDOERS).read() == before, f"a check that fails: said, unchanged: {w}")
    check(D(P("sudo", on=False)) == {"sudo": False, "sudo_left": 0} and G("list", path="/root").status_code == 403, "sudo off")

    # nothing secret anywhere, and the phone in every line
    files = "".join(open(p, errors="replace").read() for p in [str(__import__("audit").AUDIT)])
    db = b"".join(open(os.path.join(d0, f), "rb").read() for d0, _, fs_ in os.walk(os.environ["ADMINPANEL_DATA"]) for f in fs_)
    check(PW[U1].encode() not in db and json.dumps(PW[U1])[1:-1].encode() not in db and b"Right!pass-1" not in db, "the password is nowhere in the panel's files")
    lines = [json.loads(x) for x in files.splitlines()]
    pid = caps(a)["identity"]["phone"]["id"]
    mine = [x for x in lines if x["event"].startswith("fs_")]
    check(len(mine) > 15 and all(x.get("phone") == pid for x in mine) and {"fs_connect", "fs_sudo", "fs_write", "fs_bin_put", "fs_read"} <= {x["event"] for x in mine}, f"every line names the phone: {len(mine)}")

    # the ends of a connection
    P("connect", c=a2, password=PW[U1])
    check(MF.may_stay(pid) and len(fs.pool) == 2, "two phones, two connections")
    check(D(P("disconnect", acc=U1)) == {"ok": True} and G("list", path="/").status_code == 409, "disconnected")
    boss.put("/api/fs/phones", json={"enabled": False})
    check(not fs.pool and G("list", c=a2, path="/").status_code == 403, "switched off: every phone's connection is closed at once")
    boss.put("/api/fs/phones", json={"enabled": True}); P("connect", password=PW[U1])
    check(fs.token_live("phone:" + pid) and not fs.token_live("phone:nope"), "a live phone's stays")
    u = auth.load_users(); u["boss"]["role"] = "operator"; auth.save_users(u)
    check(not fs.token_live("phone:" + pid), "no longer an administrator: it goes")
    u["boss"]["role"] = "admin"; auth.save_users(u)
    a.post("/api/mobile/unpair")
    check(not fs.token_live("phone:" + pid), "unpaired: it goes")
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
