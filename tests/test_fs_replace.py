"""7.9.131: Replace in files, against a real SSH server, the real sudo and the real nginx -t and visudo.

The preview writes nothing and shows what is then written; the text is never a pattern; a file changed since is left alone;
every old version is kept or the file is not touched; files with one check are changed together or not at all; and Undo puts
back what it can. The real part runs only as root with ADMINPANEL_SUDO_TEST=1; the quick checks always."""
import os, shutil, socket, subprocess, sys, tempfile, time
os.environ.setdefault("ADMINPANEL_DATA", tempfile.mkdtemp())
sys.path.insert(0, os.getcwd())
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)

import replacer as RP
from fastapi import HTTPException
W0 = lambda **k: RP.What(**{"find": "a.b", "put": "X", **k})
sw = lambda text, **k: RP.swap(RP.pattern(W0(**k)), W0(**k).put, text)
check(sw("a.b axb A.B") == ("X axb X", 2) and sw("a.b A.B", match_case=True) == ("X A.B", 1), "the text as it is, not a pattern; case when asked")
check(sw("cat cats concat CAT", find="cat", whole=True) == ("X cats concat X", 2), "whole words")
check(sw("a.b", put=r"\\1 \\g<0> $1")[0] == r"\\1 \\g<0> $1", "the new text as it is too")
for k in ({"find": "a\nb"}, {"put": "a\nb"}, {"find": "x", "put": "x"}):
    try:
        RP.pattern(W0(**k)); check(False, f"refused: {k}")
    except HTTPException as e:
        check(e.status_code == 400, f"refused: {k}")
p = RP.pieces(RP.pattern(W0(find="mid")), "s" * 300 + "mid" + "e" * 300)
check(p == [["\u2026" + "s" * 60, 0], ["mid", 1], ["e" * 60 + "\u2026", 0]], "a long line is cut around the change")
js, html = open("static/page/files.js").read(), open("static/files.html").read()
check('repPost("/preview"' in js and 'repPost("/undo"' in js and 'id="repform"' in html and 'id="repdlg"' in html and " replacer " in open("packaging/build.sh").read(), "the page has it; packaged")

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
    subprocess.run(["/bin/sh", "-c", "rm -rf /srv/ap-grep-* /etc/nginx/conf.d/zz-ap-rep* /etc/sudoers.d/zz-ap-rep"])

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
    import replacer
    app.include_router(replacer.router)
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

    import pwd
    c1 = connect(U1)
    Q = {"user": U1}
    H = f"/home/{U1}"; D = f"{H}/site"
    os.makedirs(f"{D}/.git"); os.makedirs(f"{H}/.local/share/adminpanel-versions")
    F = {"a.conf": "host old.example;\r\nx\r\nhost OLD.example; # old.example\r\n", "b b.txt": "old.example\n" * 400, "c.txt": "oldXexample\n", ".git/config": "old.example\n",
         "big.txt": "old.example\n" + "x" * 270000, "bin": "old.example\0", "latin": None}
    def fresh():
        for n, t in F.items():
            with open(f"{D}/{n}", "wb") as f:
                f.write(b"old.example \xe9\n" if t is None else t.encode())
        subprocess.run(["chown", "-R", f"{U1}:{U1}", H], check=True)
    fresh(); os.chmod(f"{D}/a.conf", 0o640)
    RO = "/srv/ap-grep-rootfile"; open(RO, "w").write("old.example\n")
    os.symlink(f"{D}/a.conf", f"{D}/link"); 
    R = lambda n: open(f"{D}/{n}", "rb").read().decode("latin-1")
    def post(what, **k):
        r = cl.post("/api/fs/replace" + what, params=Q, json=k)
        return r.status_code, r.json()
    W1 = {"find": "old.example", "put": "new.example"}
    names = [f"{D}/{n}" for n in F] + [f"{D}/link", RO, f"{D}/gone"]
    code, d = post("/preview", paths=names, **W1)
    by = {x["path"]: x for x in d["files"]}
    check(code == 200 and set(by) == {f"{D}/a.conf", f"{D}/b b.txt", RO} and d["count"] == 404, f"the files that would change, a link once: {code} {list(by)} {d.get('count')}")
    check({x["path"].rsplit("/", 1)[-1]: x["why"] for x in d["skipped"]} == {"config": "One of Git's own files", "big.txt": "Larger than 256 KB", "bin": "Not UTF-8 text", "latin": "Not UTF-8 text", "gone": "Not there any more"}, f"left out, with the reason: {d['skipped']}")
    a = by[f"{D}/a.conf"]
    check([x["line"] for x in a["lines"]] == [1, 3] and a["lines"][0]["parts"] == [["host ", 0], ["old.example", 1], [";", 0]] and a["count"] == 3, f"every line: {a}")
    check(by[f"{D}/b b.txt"]["more"] and len(by[f"{D}/b b.txt"]["lines"]) == 300 and by[f"{D}/b b.txt"]["count"] == 400, "at most 300 lines of one shown, all counted")
    check(R("a.conf") == F["a.conf"], "nothing written")
    seen = lambda *n: [{"path": x["path"], "version": x["version"]} for x in d["files"] if not n or x["path"] in n]
    code, r = post("", files=seen(), **W1); res = {x["path"]: x for x in r["results"]}
    check(res[f"{D}/a.conf"]["ok"] and res[f"{D}/b b.txt"]["ok"] and not res[RO]["ok"] and open(RO).read() == "old.example\n", f"replaced; one it may not write is left: {res[RO]}")
    check(R("a.conf") == "host new.example;\r\nx\r\nhost new.example; # new.example\r\n" and R("b b.txt") == "new.example\n" * 400 and R("c.txt") == F["c.txt"], "line endings and other text as they were")
    check(oct(os.stat(f"{D}/a.conf").st_mode & 0o777) == "0o640" and os.stat(f"{D}/a.conf").st_uid == pwd.getpwnam(U1).pw_uid and os.path.islink(f"{D}/link"), "same owner and permissions")
    ok = [x for x in r["results"] if x["ok"]]
    code, h = 0, cl.get("/api/fs/history", params={**Q, "path": f"{D}/a.conf"}).json()
    check(h["copies"][0]["id"] == res[f"{D}/a.conf"]["id"], "the old version is in History")
    # undo; one changed since is left
    open(f"{D}/b b.txt", "a").write("later\n")
    code, u = post("/undo", files=[{k: x[k] for k in ("path", "version", "id")} for x in ok]); ur = {x["path"]: x for x in u["results"]}
    check(ur[f"{D}/a.conf"]["ok"] and R("a.conf") == F["a.conf"] and not ur[f"{D}/b b.txt"]["ok"] and R("b b.txt").endswith("later\n") and "new.example" in R("b b.txt"), f"undone, but not over a later change: {ur[D + '/b b.txt']}")
    # changed since the preview
    code, d = post("/preview", paths=[f"{D}/a.conf"], **W1); open(f"{D}/a.conf", "a").write("more\n")
    code, r = post("", files=seen(), **W1)
    check(r["results"][0]["ok"] is False and "since the preview" in r["results"][0]["why"] and R("a.conf") == F["a.conf"] + "more\n", "changed since the preview: left alone")
    # its version can't be kept
    V = f"{H}/.local/share/adminpanel-versions"; shutil.rmtree(V); open(V, "w").close()
    code, d = post("/preview", paths=[f"{D}/a.conf"], **W1); code, r = post("", files=seen(), **W1)
    check(not r["results"][0]["ok"] and "could not be kept" in r["results"][0]["why"] and "new.example" not in R("a.conf"), f"no version kept: not changed: {r}")
    os.remove(V)
    code, d = post("/preview", paths=[f"{D}/c.txt"], find="oldX", put="y" * 1000); check(d["count"] == 1, "one")
    open(f"{D}/c.txt", "w").write("z" * 1000 + "z" * 250000); code, d = post("/preview", paths=[f"{D}/c.txt"], find="z", put="zz"); code, r = post("", files=seen(), find="z", put="zz")
    check(not r["results"][0]["ok"] and "larger" in r["results"][0]["why"], "it would be too large: not changed")
    check(post("/preview", paths=["/x"] * 201, **W1)[0] == 422 and post("", files=[], **W1)[0] == 422 and post("/preview", paths=["/x"], find="a", put="a")[0] == 400, "limits")

    # with sudo: files checked together. The upstream's name is in two files
    dflt = "/etc/nginx/sites-enabled/default"
    if os.path.lexists(dflt):
        os.rename(dflt, "/root/ap-nginx-default")
    try:
        cl.post("/api/fs/sudo", params=Q, json={"on": True, "password": PW[U1]})
        N1, N2 = "/etc/nginx/conf.d/zz-ap-rep1.conf", "/etc/nginx/conf.d/zz-ap-rep2.conf"
        T1, T2 = "upstream oldapp { server 127.0.0.1:9; }\n", "server { listen 127.0.0.1:8098; location / { proxy_pass http://oldapp; } }\n"
        open(N1, "w").write(T1); open(N2, "w").write(T2)
        now = lambda: (open(N1).read(), open(N2).read())
        S = {"find": "oldapp", "put": "newapp"}
        code, d = post("/preview", paths=[N1, N2], **S)
        check([x["check"] for x in d["files"]] == ["nginx -t"] * 2, "the preview says they are checked")
        code, r = post("", files=seen(), **S)
        check(all(x["ok"] and x["reload"] for x in r["results"]) and now() == (T1.replace("old", "new"), T2.replace("old", "new")) and os.stat(N1).st_uid == 0, f"two files, one check at the end: {r}")
        code, u = post("/undo", files=[{k: x[k] for k in ("path", "version", "id")} for x in r["results"]])
        check(all(x["ok"] for x in u["results"]) and now() == (T1, T2), f"and undone together: {u}")
        code, d = post("/preview", paths=[N1, N2], find="server", put="sarver"); code, r = post("", files=seen(), find="server", put="sarver")
        check(not any(x["ok"] for x in r["results"]) and "sarver" in r["results"][0]["output"] and r["results"][0]["force"] and now() == (T1, T2), f"the check fails: all put back: {r['results'][0]}")
        files = [{"path": x["path"], "version": x["version"]} for x in r["results"]]
        code, r = post("", files=files, force=True, find="server", put="sarver")
        check(all(x["ok"] for x in r["results"]) and "sarver" in now()[0], f"anyway, when asked: {r}")
        os.remove(N1); os.remove(N2)
        SD = "/etc/sudoers.d/zz-ap-rep"; open(SD, "w").write("# ALL=(ALL) x\nnobody ALL=(ALL) ALL\n"); os.chmod(SD, 0o440)
        code, d = post("/preview", paths=[SD, RO], find="ALL)", put="ALL"); code, r = post("", files=seen(SD), force=True, find="ALL)", put="ALL")
        x = r["results"][0]
        check(not x["ok"] and x["check"] == "visudo -c" and not x["force"] and "(ALL)" in open(SD).read(), f"a sudoers file is never left broken, even when asked: {x}")
        code, d = post("/preview", paths=[RO], **W1); code, r = post("", files=seen(), **W1)
        check(r["results"][0]["ok"] and r["results"][0]["id"][0] == "s" and open(RO).read() == "new.example\n" and os.stat(RO).st_uid == 0, "a file of root's, with sudo")
    finally:
        if os.path.lexists("/root/ap-nginx-default"):
            os.rename("/root/ap-nginx-default", dflt)
    check({x[0][2] for x in logged} >= {"fs_replace", "fs_replace_undo", "fs_replace_back", "fs_write"} and "new.example" not in str(logged), "audited, without the texts")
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
