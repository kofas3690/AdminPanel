"""7.9.123: the File manager's recycle bin, against a real SSH server, the server's own python3 and the real sudo.

Deleting moves items to the account's desktop-style bin (or root's with sudo); names that clash, links, odd names and
permissions kept; put back where they were, never over anything; another disk gets a bin of its own or says it can't;
the folders Delete never takes are never moved; 30 days for what the panel put there and never a desktop's own; another
account and made-up items get nothing; a bin that is not the account's own is not used. The real part runs only as root
with ADMINPANEL_SUDO_TEST=1; the quick checks always."""
import os, pwd, shutil, socket, subprocess, sys, tempfile, time
os.environ.setdefault("ADMINPANEL_DATA", tempfile.mkdtemp())
sys.path.insert(0, os.getcwd())
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)

import recyclebin
js, html = open("static/page/files.js").read(), open("static/files.html").read()
check('post("bin/put"' in js and 'post("bin/restore"' in js and 'post("bin/purge"' in js and 'id="bindlg"' in html and 'id="deldlg"' in html, "the page has it")
check("There is no recycle bin" not in js and "Delete for good" in html, "Delete asks: the bin, or for good")
check("binstore recyclebin" in open("packaging/build.sh").read() and "RENAME_NOREPLACE" in recyclebin.PROGRAM, "packaged, and the program is sent as it is")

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
    subprocess.run(["rm", "-f", "/etc/ap-bin-test.conf", "/etc/ap-bin-evil"])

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
    app.include_router(recyclebin.router)
    recyclebin.audit = lambda *a, **k: logged.append((a, k))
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
    HOME = f"/home/{U1}"
    T = f"{HOME}/.local/share/Trash"
    Q = {"user": U1}
    uid = pwd.getpwnam(U1).pw_uid
    def own(*ps):
        for p in ps:
            shutil.chown(p, U1, U1)
    def mk(p, text="x\n"):
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w") as f:
            f.write(text)
        own(p)
        return p
    def do(op, **k):
        r = cl.post("/api/fs/bin/" + op, params=Q, json=k)
        return r.status_code, r.json()
    def items():
        r = cl.get("/api/fs/bin", params=Q)
        return r.json()["items"] if r.status_code == 200 else r.text
    ref = lambda x, store="yours": {"store": store, "bin": x["bin"], "name": x["name"]}
    r = cl.get("/api/fs/bin", params=Q)
    check(r.status_code == 200 and r.json()["items"] == [] and not os.path.exists(T), "empty, and looking makes nothing")
    a = mk(f"{HOME}/a b.txt", "first\n"); os.chmod(a, 0o640)
    os.makedirs(f"{HOME}/dir/sub"); mk(f"{HOME}/dir/sub/f"); own(f"{HOME}/dir", f"{HOME}/dir/sub")
    os.symlink("/etc/passwd", f"{HOME}/link"); odd = mk(f"{HOME}/na\u00efve 100% #1\n.txt")
    code, j = do("put", paths=[a, f"{HOME}/dir", f"{HOME}/link", odd])
    check(code == 200 and len(j["moved"]) == 4 and not j["failed"] and not any(os.path.lexists(p) for p in (a, f"{HOME}/dir", f"{HOME}/link", odd)), f"four items moved: {j}")
    check(os.path.exists("/etc/passwd") and os.stat(T).st_mode & 0o777 == 0o700 and os.stat(T).st_uid == uid, "a link's target is untouched; the bin is the account's only")
    info = open(f"{T}/info/a b.txt.trashinfo").read()
    check(info.startswith("[Trash Info]\nPath=" + HOME + "/a%20b.txt\nDeletionDate=20"), f"the layout desktops use: {info!r}")
    mk(a, "second\n")
    do("put", paths=[a])
    ls = items()
    check(len(ls) == 5 and sum(x["path"] == a for x in ls) == 2 and len({x["name"] for x in ls}) == 5 and all(x["days"] in (29, 30) for x in ls), "the same name twice: both kept")
    check(next(x for x in ls if x["path"] == f"{HOME}/dir")["dir"] and any(x["path"] == odd for x in ls), "folders and odd names listed right")

    first = next(x for x in ls if x["path"] == a and open(f"{x['bin']}/files/{x['name']}").read() == "first\n")
    second = next(x for x in ls if x["path"] == a and x is not first)
    code, j = do("restore", items=[ref(first), ref(next(x for x in ls if x["path"] == odd))])
    check(code == 200 and len(j["restored"]) == 2 and open(a).read() == "first\n" and os.stat(a).st_mode & 0o777 == 0o640 and os.path.exists(odd), f"put back, permissions kept: {j}")
    code, j = do("restore", items=[ref(second)])
    check(j["restored"] == [] and j["failed"][0]["there"] is True and open(a).read() == "first\n", f"never over what is there: {j}")
    code, j = do("restore", items=[ref(second)], rename=True)
    check(j["restored"] == [f"{HOME}/a b (restored).txt"] and open(f"{HOME}/a b (restored).txt").read() == "second\n", f"beside it when asked: {j}")
    os.makedirs(f"{HOME}/gone/deep"); own(f"{HOME}/gone", f"{HOME}/gone/deep"); g = mk(f"{HOME}/gone/deep/g.txt")
    code, j = do("put", paths=[g]); x = j["moved"][0]; shutil.rmtree(f"{HOME}/gone")
    code, j = do("restore", items=[ref(x)])
    check(j["restored"] == [g] and os.path.exists(g) and os.stat(f"{HOME}/gone").st_uid == uid, "its folder is made again when it is gone")

    # what is refused
    for bad in ("/", HOME, "/etc", "/usr", "/var/lib"):
        check(do("put", paths=[bad])[0] == 400, f"never moved: {bad}")
    code, j = do("put", paths=["/etc/hostname", f"{HOME}/nope"])
    check(code == 200 and not j["moved"] and [x["why"] for x in j["failed"]] == ["Permission denied", "It is not there any more"] and os.path.exists("/etc/hostname"), f"what the account may not move, or is not there: {j}")
    check(not [n for n in os.listdir(f"{T}/info") if n.startswith(("hostname", "nope"))], "and nothing left behind in the bin")
    code, j = do("put", paths=[f"{T}/files/dir"])
    check(j["failed"] and "already" in j["failed"][0]["why"], "an item of the bin is not put in it again")
    code, j = do("put", paths=[f"{HOME}/.local"])
    check(j["failed"] and os.path.isdir(T), f"nor a folder the bin is in: {j}")
    for it in ({"bin": "/etc", "name": "hostname"}, {"bin": T, "name": "../../../../etc/hostname"}, {"bin": T, "name": "nope"}):
        code, j = do("purge", items=[{"store": "yours", **it}])
        check(code == 200 and j["removed"] == 0 and os.path.exists("/etc/hostname"), f"a made-up item: nothing removed: {it}")
        code, j = do("restore", items=[{"store": "yours", **it}])
        check(code == 200 and not j["restored"], "nor put back")
    check(do("purge")[0] == 400 and do("purge", items=[{"store": "root", "bin": "/root/.local/share/Trash", "name": "x"}])[0] == 403, "nothing chosen, or root's without sudo: refused")

    # for good
    ro = f"{HOME}/ro/in"; os.makedirs(ro); mk(f"{ro}/f"); own(f"{HOME}/ro", ro); os.chmod(ro, 0o500)
    code, j = do("put", paths=[f"{HOME}/ro"]); x = j["moved"][0]
    code, j = do("purge", items=[ref(x)])
    check(j == {"removed": 1, "failed": []} and not os.path.lexists(f"{T}/files/ro") and not os.path.exists(f"{T}/info/ro.trashinfo"), f"a folder with a read-only one inside, for good: {j}")
    # 30 days: only what the panel put there
    old = time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(time.time() - 31 * 86400))
    for name, mark in (("old-panel", "X-AdminPanel=1\n"), ("old-desktop", "")):
        mk(f"{T}/files/{name}"); mk(f"{T}/info/{name}.trashinfo", f"[Trash Info]\nPath={HOME}/{name}\nDeletionDate={old}\n{mark}")
    r = cl.get("/api/fs/bin", params=Q).json()
    names = {x["name"]: x for x in r["items"]}
    check(r["expired"] == 1 and "old-panel" not in names and names["old-desktop"]["days"] is None and not os.path.exists(f"{T}/files/old-panel"), "after 30 days: the panel's removed, a desktop's own left")

    # another disk
    D = f"/mnt/ap-bin-{os.getpid()}"
    os.makedirs(D)
    mounted = subprocess.run(["mount", "-t", "tmpfs", "-o", "mode=755", "tmpfs", D], capture_output=True).returncode == 0
    if mounted:
        try:
            os.makedirs(f"{D}/data"); own(f"{D}/data"); m = mk(f"{D}/data/m.txt", "on another disk\n")
            code, j = do("put", paths=[m])
            check(j["failed"] and j["failed"][0]["disk"] is True and os.path.exists(m), f"another disk where it may not make a bin: said, not moved: {j}")
            os.chmod(D, 0o1777)
            os.makedirs(f"{D}/.Trash-{uid}")                    # someone else's folder with the bin's name
            code, j = do("put", paths=[m])
            check(j["failed"] and j["failed"][0]["disk"] and not os.listdir(f"{D}/.Trash-{uid}"), "a bin that is not the account's own is not used")
            os.rmdir(f"{D}/.Trash-{uid}")
            code, j = do("put", paths=[m])
            check(len(j["moved"]) == 1 and j["moved"][0]["bin"] == f"{D}/.Trash-{uid}" and "Path=data/m.txt" in open(f"{D}/.Trash-{uid}/info/m.txt.trashinfo").read(), f"where it may: a bin on that disk: {j}")
            x = next(x for x in items() if x["path"] == m)
            code, j = do("restore", items=[ref(x)])
            check(j["restored"] == [m] and open(m).read() == "on another disk\n", "listed with the rest, and put back")
        finally:
            subprocess.run(["umount", D])
    else:
        print("skip another disk: mounting is not allowed here")
    os.rmdir(D)

    # with sudo: root's bin
    RT = "/root/.local/share/Trash"
    had = os.path.exists(RT)
    cl.post("/api/fs/sudo", params=Q, json={"on": True, "password": PW[U1]})
    with open("/etc/ap-bin-test.conf", "w") as f:
        f.write("root's\n")
    os.chmod("/etc/ap-bin-test.conf", 0o600)
    code, j = do("put", paths=["/etc/ap-bin-test.conf"])
    check(code == 200 and j["sudo"] and j["moved"][0]["bin"] == RT and not os.path.exists("/etc/ap-bin-test.conf") and os.stat(RT).st_mode & 0o777 == 0o700, f"with sudo: root's bin: {j}")
    ls = items()
    rx = next(x for x in ls if x["path"] == "/etc/ap-bin-test.conf")
    check(rx["store"] == "root" and any(x["store"] == "yours" for x in ls), "both bins listed")
    cl.post("/api/fs/sudo", params=Q, json={"on": False})
    check(all(x["store"] == "yours" for x in items()) and do("restore", items=[ref(rx, "root")])[0] == 403, "without sudo, only the account's own")
    cl.post("/api/fs/sudo", params=Q, json={"on": True, "password": PW[U1]})
    code, j = do("restore", items=[ref(rx, "root")])
    st = os.stat("/etc/ap-bin-test.conf")
    check(j["restored"] == ["/etc/ap-bin-test.conf"] and st.st_uid == 0 and st.st_mode & 0o777 == 0o600, f"put back as it was, root's: {j}")
    # an account's bin can't make root put a file somewhere
    mk(f"{T}/files/evil", "evil\n"); mk(f"{T}/info/evil.trashinfo", "[Trash Info]\nPath=/etc/ap-bin-evil\nDeletionDate=2026-12-30T10:00:00\n")
    code, j = do("restore", items=[{"store": "yours", "bin": T, "name": "evil"}])
    j2 = do("restore", items=[{"store": "root", "bin": T, "name": "evil"}])[1]
    check(not j["restored"] and not j2["restored"] and not os.path.exists("/etc/ap-bin-evil"), f"the account's own bin is never used as root: {j} {j2}")
    code, j = do("put", paths=["/etc/ssh"])
    check(code == 400 and os.path.isdir("/etc/ssh"), "a folder the server needs: not even with sudo")
    if not had:
        code, j = do("purge", all=True)
        check(code == 200 and items() == [] and not j["failed"], f"emptied, both: {j}")
        shutil.rmtree(RT)
    r = cl.post("/api/fs/delete", params=Q, json={"paths": ["/etc/ap-bin-test.conf"]})
    check(r.status_code == 200 and not os.path.exists("/etc/ap-bin-test.conf"), "Delete for good works as before")
    check({"fs_bin_put", "fs_bin_restore", "fs_bin_purge"} <= {a[2] for a, k in logged}, "audited")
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
