"""7.9.116: reload after a safe save, against a real SSH server, the real sudo and the real nginx -t.

systemctl and journalctl are stand-ins put first on sudo's PATH (/usr/local/sbin): a service's state is a file, and its
reload succeeds, fails while it keeps running, or stops it. A checked save of an nginx file offers a reload; the reload
checks once more, reloads, watches, and says how it went, with the service's log lines when it did not; a file that
fails its check is not reloaded; a service that is not running is not; SSH started per connection by ssh.socket is said;
fstab gets daemon-reload; without sudo nothing. Runs only as root with ADMINPANEL_SUDO_TEST=1; the quick checks always."""
import os, shutil, socket, subprocess, sys, tempfile, time
os.environ.setdefault("ADMINPANEL_DATA", tempfile.mkdtemp())
sys.path.insert(0, os.getcwd())
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)

import fs as fs0
check(fs0.reload_of("/etc/nginx/conf.d/a.conf") == {"name": "nginx", "what": "reload"} and fs0.reload_of("/etc/fstab")["what"] == "daemon-reload"
      and fs0.reload_of("/etc/ssh/sshd_config")["name"] == "SSH" and fs0.reload_of("/etc/sudoers") is None and fs0.reload_of("/etc/hosts") is None, "which files offer a reload")
js, html = open("static/page/files.js").read(), open("static/files.html").read()
check('U("reload")' in js and 'id="erbtn"' in html and "offerReload(d.reload)" in js, "the editor has it")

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
    subprocess.run(["rm", "-rf", "/usr/local/sbin/systemctl", "/usr/local/sbin/journalctl", "/run/ap-fake-systemd", "/etc/nginx/conf.d/zz-ap-reload.conf"])
    if os.path.lexists("/root/ap-nginx-default") and not os.path.lexists("/etc/nginx/sites-enabled/default"):
        os.rename("/root/ap-nginx-default", "/etc/nginx/sites-enabled/default")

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

    F = "/run/ap-fake-systemd"
    os.makedirs(F, exist_ok=True)
    FAKES = {"/usr/local/sbin/systemctl": r"""#!/bin/sh
F=/run/ap-fake-systemd
echo "$*" >> $F/calls
case "$1" in
  show) shift; while [ "$1" != "--" ]; do shift; done; u="$2"
        if [ -f "$F/$u" ]; then echo LoadState=loaded; echo "ActiveState=$(cat $F/$u)"; echo SubState=running
        else echo LoadState=not-found; echo ActiveState=inactive; echo SubState=dead; fi ;;
  reload) u="$3"; how=$(cat "$F/$u.reload" 2>/dev/null || echo ok)
        case "$how" in ok) exit 0 ;; fail) echo "Job for $u failed." >&2; exit 1 ;; die) echo failed > "$F/$u"; exit 0 ;; esac ;;
  daemon-reload) exit 0 ;;
esac
""", "/usr/local/sbin/journalctl": r"""#!/bin/sh
echo "2026-12-29T16:30:00 web nginx[123]: [emerg] something went wrong in a fake way"
"""}
    for path, text in FAKES.items():
        with open(path, "w") as f:
            f.write(text)
        os.chmod(path, 0o755)
    def unit(u, state="active", how="ok"):
        open(f"{F}/{u}", "w").write(state); open(f"{F}/{u}.reload", "w").write(how)
    fs.WATCH_SECONDS = 2
    c1 = connect(U1)
    Q = {"user": U1}
    def rd(path):
        return cl.get("/api/fs/read", params={**Q, "path": path}).json()
    def wr(path, text, force=False):
        return cl.put("/api/fs/write", params=Q, json={"path": path, "text": text, "version": rd(path)["version"], "force": force})
    def rl(path):
        r = cl.post("/api/fs/reload", params=Q, json={"path": path})
        return r.status_code, r.json()
    keep_default = os.path.lexists("/etc/nginx/sites-enabled/default")
    if keep_default:
        os.rename("/etc/nginx/sites-enabled/default", "/root/ap-nginx-default")
    ng = "/etc/nginx/conf.d/zz-ap-reload.conf"
    open(ng, "w").write("# empty\n")
    code, j = rl(ng)
    check(code == 403, "without sudo: refused")
    cl.post("/api/fs/sudo", params=Q, json={"on": True, "password": PW[U1]})
    unit("nginx.service")
    r = wr(ng, "server { listen 127.0.0.1:8098; return 204; }\n")
    check(r.status_code == 200 and r.json()["reload"] == {"name": "nginx", "what": "reload"}, f"a checked save offers a reload: {r.text[:200]}")
    code, j = rl(ng)
    check(code == 200 and j["ok"] and j["unit"] == "nginx.service" and "running with the new settings" in j["message"], f"reloaded: {code} {j}")
    check("reload -- nginx.service" in open(f"{F}/calls").read(), "systemctl reload, never restart")
    unit("nginx.service", how="fail")
    code, j = rl(ng)
    check(code == 200 and not j["ok"] and "still running, with its old settings" in j["message"] and "fake way" in j["log"], f"a failed reload, still running: {j}")
    unit("nginx.service", how="die")
    code, j = rl(ng)
    check(not j["ok"] and "not running after the reload" in j["message"] and j["log"], f"stopped after the reload: {j['message']}")
    unit("nginx.service", state="inactive")
    code, j = rl(ng)
    check(code == 409 and "not running" in j["detail"], f"not running: not reloaded: {code}")
    unit("nginx.service")
    wr(ng, "server { broken_on_purpose; }\n", force=True)
    n0 = open(f"{F}/calls").read().count("reload --")
    code, j = rl(ng)
    check(code == 422 and "keeps its old settings" in j["detail"]["message"] and open(f"{F}/calls").read().count("reload --") == n0, "a file that fails its check: not reloaded")
    os.remove(ng)
    if keep_default:
        os.rename("/root/ap-nginx-default", "/etc/nginx/sites-enabled/default")
    # SSH started per connection
    for u in ("ssh.service", "sshd.service", "ssh.socket"):
        for x in (f"{F}/{u}", f"{F}/{u}.reload"):
            if os.path.exists(x):
                os.remove(x)
    unit("ssh.service", state="inactive"); unit("ssh.socket")
    code, j = rl("/etc/ssh/sshd_config")
    check(code == 200 and j["state"] == "socket" and "each new connection" in j["message"], f"ssh.socket: said: {code} {j}")
    os.remove(f"{F}/ssh.service"); unit("sshd.service")
    code, j = rl("/etc/ssh/sshd_config")
    check(code == 200 and j["unit"] == "sshd.service" and j["ok"], f"sshd.service on Fedora: {j}")
    code, j = rl("/etc/fstab")
    check(code == 200 and j["ok"] and "daemon-reload" in open(f"{F}/calls").read() and "Nothing was mounted" in j["message"], "fstab: daemon-reload")
    code, j = rl("/etc/hosts")
    check(code == 400, "a file without a reload: refused")
    check(any(a[2] == "fs_reload" for a, k in logged), "audited")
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
