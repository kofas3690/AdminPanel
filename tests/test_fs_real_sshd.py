"""7.9.21: the whole File manager against a real SSH server, so a change in how an SSH server answers (Kali's OpenSSH
10 broke folder listing in 7.9.18) is caught before a release, not on a server.

The test starts its own sshd on a free port of 127.0.0.1, with its own host key and a throwaway key for the account
running the test (any account: sshd started by a normal account can sign in only that account). It then drives every
File manager route through FastAPI, with both SFTP servers OpenSSH has (sftp-server and internal-sftp), each call under
a time limit. Without sshd it says so and passes: there is nothing to test against."""
import os, shutil, socket, subprocess, sys, tempfile, threading, time, pwd
os.environ.setdefault("ADMINPANEL_DATA", tempfile.mkdtemp())
sys.path.insert(0, os.getcwd())
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)

SSHD = shutil.which("sshd") or next((p for p in ("/usr/sbin/sshd", "/usr/bin/sshd") if os.path.exists(p)), "")
SFTP_SERVER = next((p for p in ("/usr/lib/openssh/sftp-server", "/usr/libexec/openssh/sftp-server", "/usr/lib/ssh/sftp-server")
                    if os.path.exists(p)), "")
KEYGEN = shutil.which("ssh-keygen")
if not (SSHD and KEYGEN):
    print("SKIP: no sshd or ssh-keygen here, nothing to test against")
    raise SystemExit(0)

import paramiko
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient
import fs, auth

me = pwd.getpwuid(os.getuid())
W = tempfile.mkdtemp(prefix="ap-sshd-")
os.chmod(W, 0o755)
for k in ("host", "user"):
    subprocess.run([KEYGEN, "-q", "-t", "ed25519", "-N", "", "-f", f"{W}/{k}"], check=True)
shutil.copy(f"{W}/user.pub", f"{W}/authorized_keys")
os.chmod(f"{W}/authorized_keys", 0o600)
with socket.socket() as so:
    so.bind(("127.0.0.1", 0))
    PORT = so.getsockname()[1]

def start(subsystem):
    cfg = f"{W}/sshd_config"
    with open(cfg, "w") as f:
        f.write(f"Port {PORT}\nListenAddress 127.0.0.1\nHostKey {W}/host\nPidFile {W}/pid\nUsePAM no\nStrictModes no\n"
                f"PubkeyAuthentication yes\nPasswordAuthentication no\nKbdInteractiveAuthentication no\n"
                f"AuthorizedKeysFile {W}/authorized_keys\nPermitRootLogin yes\nSubsystem sftp {subsystem}\n")
    os.makedirs("/run/sshd", exist_ok=True) if os.getuid() == 0 else None
    p = subprocess.Popen([SSHD, "-D", "-e", "-f", cfg], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
    for _ in range(50):
        try:
            socket.create_connection(("127.0.0.1", PORT), 0.2).close()
            return p
        except OSError:
            if p.poll() is not None:
                break
            time.sleep(0.1)
    p.kill()
    print("SKIP: sshd would not start here:", (p.stderr.read() or "")[-300:])
    raise SystemExit(0)

def limited(fn, limit=60):
    out = {}
    th = threading.Thread(target=lambda: out.update(r=fn()), daemon=True)
    th.start(); th.join(limit)
    return out.get("r", "HANG") if not th.is_alive() else "HANG"

app = FastAPI()
app.include_router(fs.router)
app.dependency_overrides[fs.current_user] = lambda: "boss"
CONN = {}
def fake_conn(request: Request, user: str):
    return CONN["c"]
app.dependency_overrides[fs.conn_dep] = fake_conn
fs.audit = lambda *a, **k: None
cl = TestClient(app, cookies={"session": "tok"})
Q = {"user": me.pw_name}

for name, sub in (("sftp-server", SFTP_SERVER), ("internal-sftp", "internal-sftp")):
    if not sub:
        print(f"SKIP {name}: not installed")
        continue
    proc = start(sub)
    try:
        c = paramiko.SSHClient(); c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        c.connect("127.0.0.1", PORT, me.pw_name, key_filename=f"{W}/user", look_for_keys=False, allow_agent=False, timeout=10)
        CONN["c"] = fs.Conn(c, me.pw_name, me.pw_dir, "tok")
        fs.pool[("tok", me.pw_name)] = CONN["c"]
        D = f"{W}/area-{name}"
        os.mkdir(D)
        for i in range(700):
            open(f"{D}/f{i:03}", "w").close()
        r = limited(lambda: cl.get("/api/fs/list", params={**Q, "path": D}))
        check(r != "HANG" and r.status_code == 200 and len(r.json()["items"]) == 700 and r.json()["free"], f"{name}: list 700 files")
        r = limited(lambda: cl.get("/api/fs/list", params={**Q, "path": "/usr/bin", "dirs_only": True}))
        check(r != "HANG" and r.status_code == 200, f"{name}: list folders only of /usr/bin")
        r = limited(lambda: cl.post("/api/fs/mkdir", params=Q, json={"path": f"{D}/sub"}))
        check(r != "HANG" and r.status_code == 200 and os.path.isdir(f"{D}/sub"), f"{name}: new folder")
        r = limited(lambda: cl.post("/api/fs/newfile", params=Q, json={"path": f"{D}/note.txt"}))
        check(r != "HANG" and r.status_code == 200 and os.path.isfile(f"{D}/note.txt"), f"{name}: new file")
        r = limited(lambda: cl.get("/api/fs/read", params={**Q, "path": f"{D}/note.txt"}))
        ver = r.json().get("version") if r != "HANG" and r.status_code == 200 else None
        check(ver is not None, f"{name}: open a text file")
        r = limited(lambda: cl.put("/api/fs/write", params=Q, json={"path": f"{D}/note.txt", "text": "héllo $HOME 100%\n", "version": ver}))
        check(r != "HANG" and r.status_code == 200 and open(f"{D}/note.txt", encoding="utf-8").read() == "héllo $HOME 100%\n", f"{name}: save it")
        big = os.urandom(6_000_000)
        r = limited(lambda: cl.put("/api/fs/upload", params={**Q, "path": f"{D}/big.bin"}, content=big), 120)
        check(r != "HANG" and r.status_code == 200 and open(f"{D}/big.bin", "rb").read() == big, f"{name}: upload 6 MB")
        r = limited(lambda: cl.get("/api/fs/download", params={**Q, "path": f"{D}/big.bin"}), 120)
        check(r != "HANG" and r.status_code == 200 and r.content == big, f"{name}: download it, byte for byte")
        r = limited(lambda: cl.post("/api/fs/link", params=Q, json={"path": f"{D}/big.bin"}))
        check(r != "HANG" and r.status_code == 200 and r.json()["size"] == len(big), f"{name}: a download link")
        r = limited(lambda: cl.post("/api/fs/rename", params=Q, json={"path": f"{D}/note.txt", "new_name": "renamed.txt"}))
        check(r != "HANG" and r.status_code == 200 and os.path.exists(f"{D}/renamed.txt"), f"{name}: rename")
        r = limited(lambda: cl.post("/api/fs/chmod", params=Q, json={"path": f"{D}/renamed.txt", "mode": "640"}))
        check(r != "HANG" and r.status_code == 200 and oct(os.stat(f"{D}/renamed.txt").st_mode & 0o777) == "0o640", f"{name}: permissions")
        r = limited(lambda: cl.post("/api/fs/copy", params=Q, json={"paths": [f"{D}/renamed.txt"], "dest": f"{D}/sub"}))
        check(r != "HANG" and r.status_code == 200 and os.path.exists(f"{D}/sub/renamed.txt"), f"{name}: copy")
        r = limited(lambda: cl.post("/api/fs/move", params=Q, json={"paths": [f"{D}/big.bin"], "dest": f"{D}/sub"}))
        check(r != "HANG" and r.status_code == 200 and os.path.exists(f"{D}/sub/big.bin"), f"{name}: move")
        os.symlink(f"{D}/sub", f"{D}/link")
        r = limited(lambda: cl.get("/api/fs/info", params={**Q, "path": f"{D}/link"}))
        check(r != "HANG" and r.status_code == 200 and r.json()["type"] == "link" and r.json()["link_dir"], f"{name}: a link to a folder")
        r = limited(lambda: cl.get("/api/fs/info", params={**Q, "path": f"{D}/sub", "size": True}))
        check(r != "HANG" and r.status_code == 200 and r.json().get("dir_size", 0) >= len(big), f"{name}: a folder's size")
        r = limited(lambda: cl.post("/api/fs/delete", params=Q, json={"paths": [f"{D}/sub", f"{D}/link"]}))
        check(r != "HANG" and r.status_code == 200 and not os.path.exists(f"{D}/sub"), f"{name}: delete a folder")
        r = limited(lambda: cl.get("/api/fs/list", params={**Q, "path": f"{D}/missing"}))
        check(r != "HANG" and r.status_code == 404, f"{name}: a missing folder is 404, not an error")
        for _ in range(3):                           # the connection stays usable: no answers left over
            r = limited(lambda: cl.get("/api/fs/list", params={**Q, "path": D}))
        check(r != "HANG" and r.status_code == 200, f"{name}: the connection is still fine after all that")
        c.close()
    finally:
        proc.terminate()
        proc.wait(10)
shutil.rmtree(W, ignore_errors=True)
print("\n" + ("ALL OK" if not fails else f"{len(fails)} FAILED"))
raise SystemExit(1 if fails else 0)
