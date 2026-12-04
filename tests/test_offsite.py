"""Copy the backups to another server (6.99.0): the helper's settings, key, host key trust (only the fingerprint a person
compared), the rsync it runs (only finished backups, strict host key, its own key, no agent or password, removal only
with "mirror"), its error words, the routes (administrators only, audited), the daily copy and the alerts, the page and
the packaging (rsync installed with the package). The real thing was run against an SSH server with rrsync -wo."""
import io, json, os, sys, tempfile, contextlib, types, time
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, os.getcwd())
fails = []
def check(c, m):
    if not c:
        fails.append(m); print("FAIL", m)
class Refused(Exception):
    def __init__(self, msg, code): super().__init__(msg); self.code = code
p = "packaging/live/sbin/adminpanel-offsite"
H = {"__name__": "helper"}
exec(compile(open(p).read().rstrip()[: -len("main()")], p, "exec"), H)
H["die"] = lambda msg, code=2: (_ for _ in ()).throw(Refused(msg, code))
base = os.path.join(d, "offsite")
for k, v in (("DIR", base), ("KEY", base + "/id_ed25519"), ("KNOWN", base + "/known_hosts"), ("CONF", base + "/config.json"),
             ("LAST", base + "/last.json"), ("HIST", base + "/history.json"), ("LOCK", base + "/run.lock")):
    H[k] = v
HOSTLINE = "[backup.example.com]:2222 ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIJNxJA9fOv3NPV518FlF22xlclmc5n5JIFDSxv5HIOl3"
FP = "SHA256:z0X68ZdqObriFoLSYcS5+lKU2PItNmdvo0e4ZlsaMxY"
FP2 = "SHA256:" + "B" * 43
calls = []
def fakerun(args, **k):
    calls.append(args)
    ok = lambda out="": types.SimpleNamespace(returncode=0, stdout=out, stderr="")
    if args[0] == H["KEYGEN"] and "-f" in args:
        open(args[-1], "w").write("PRIVATE"); open(args[-1] + ".pub", "w").write("ssh-ed25519 AAAAPUB adminpanel-backups@web1\n"); return ok()
    if args[0] == H["KEYGEN"] and args[1] == "-lf":
        line = k.get("input", "")
        return ok("256 " + (FP if "AAAAC3" in line else FP2) + " no comment (ED25519)\n")
    if args[0] == H["KEYSCAN"]:
        return ok(HOSTLINE.split(" ", 1)[1].join(["[backup.example.com]:2222 ", ""]) + "\n" + "[backup.example.com]:2222 ssh-rsa AAAAB3other\n")
    if args[0] == H["RSYNC"]:
        return ok("")
    raise AssertionError(args)
H["subprocess"] = types.SimpleNamespace(run=fakerun, PIPE=-1, STDOUT=-2, DEVNULL=-3)
def call(f, *a, stdin=None):
    if stdin is not None:
        H["sys"] = types.SimpleNamespace(stdin=io.StringIO(stdin), exit=sys.exit, stderr=sys.stderr, argv=[])
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out):
            H[f](*a)
        return json.loads(out.getvalue().strip().splitlines()[-1])
    except Refused as e:
        return ("REFUSED", e.code, str(e))
s = call("cmd_set", stdin=json.dumps({"host": "backup.example.com", "port": 2222, "user": "backups", "path": "/home/backups/web1", "hour": 3}))
check(s["host"] == "backup.example.com" and s["rrsync"] is True and s["mirror"] is True and os.path.exists(H["KEY"]), f"saved, key made {s}")
check(oct(os.stat(base).st_mode)[-3:] == "700" and oct(os.stat(H["CONF"]).st_mode)[-3:] == "600", "root only")
for bad in ({"host": "bad host"}, {"host": "-oProxyCommand=x"}, {"port": 0}, {"port": "22"}, {"user": "Root;"}, {"path": "/a/../etc"}, {"path": "web1"},
            {"path": "/a b"}, {"hour": 24}, {"bwlimit_kb": -1}, {"enabled": "yes"}, {"evil": 1}):
    check(call("cmd_set", stdin=json.dumps(bad))[0] == "REFUSED", f"refused {bad}")
check(call("cmd_set", stdin=json.dumps({"rrsync": False, "path": "backups/web1"}))["path"] == "backups/web1", "a relative folder without rrsync")
call("cmd_set", stdin=json.dumps({"rrsync": True, "path": "/home/backups/web1"}))
st = call("cmd_status")
check(st["authorized_keys_line"] == 'command="rrsync -wo /home/backups/web1",restrict ssh-ed25519 AAAAPUB adminpanel-backups@web1' and st["trusted"] is None, f"the line {st['authorized_keys_line']}")
check(call("cmd_scan", "backup.example.com", "2222")["keys"][0] == {"key_type": "ssh-ed25519", "fingerprint": FP}, "scan")
check(call("cmd_scan", "bad host", "22")[0] == "REFUSED" and call("cmd_scan", "backup.example.com", "x")[0] == "REFUSED", "scan refuses")
check(call("cmd_trust", "backup.example.com", "2222", "SHA256:" + "C" * 43)[0] == "REFUSED" and not os.path.exists(H["KNOWN"]), "an unseen fingerprint is never trusted")
check(call("cmd_trust", "other.example.com", "2222", FP)[0] == "REFUSED", "only the saved server")
check(call("cmd_trust", "backup.example.com", "2222", FP) == {"key_type": "ssh-ed25519", "fingerprint": FP}, "trusted")
check(open(H["KNOWN"]).read().split()[:2] == ["[backup.example.com]:2222", "ssh-ed25519"] and len(open(H["KNOWN"]).read().splitlines()) == 1, "only that key")
c = H["load"]()
args = H["rsync_base"](c)
e = args[args.index("-e") + 1]
for o in ("StrictHostKeyChecking=yes", "UserKnownHostsFile=" + H["KNOWN"], "IdentitiesOnly=yes", "IdentityAgent=none", "BatchMode=yes", "PasswordAuthentication=no", "-F /dev/null"):
    check(o in e, "ssh " + o)
check("--include=/adminpanel-backup-[0-9]*.tar.gz" in args and "--include=/adminpanel-ctr--*.tar.gz" in args and args[args.index("--include=/adminpanel-ctr--*.tar.gz") + 1] == "--exclude=*", "only finished backups")
check(H["remote"](c) == "backups@backup.example.com:./", "with rrsync: the folder is the other server's choice")
c2 = dict(c, rrsync=False, path="/srv/b"); check(H["remote"](c2) == "backups@backup.example.com:/srv/b/", "without rrsync")
c3 = dict(c, host="2001:db8::5"); check(H["remote"](c3) == "backups@[2001:db8::5]:./", "IPv6")
check("--bwlimit=500" in H["rsync_base"](dict(c, bwlimit_kb=500)), "speed limit")
# a run: the lines rsync prints, its numbers, removal only with mirror
src = os.path.join(d, "src"); os.makedirs(src)
H["source"] = lambda: src
STATS = ["<f+++++++++ adminpanel-backup-20261204-030000.tar.gz", "*deleting   adminpanel-backup-20261120-030000.tar.gz", "Number of files: 4 (reg: 3, dir: 1)",
         "Number of regular files transferred: 1", "Number of deleted files: 1", "Total file size: 3,001,500 bytes", "Total transferred file size: 3,000,000 bytes"]
runs = []
class FakeP:
    def __init__(self, a, **k):
        runs.append(a); self.stdout = iter(l + "\n" for l in (STATS if not code["fail"] else ["Host key verification failed.", "rsync error: unexplained error (code 255)"]))
    def wait(self): return 255 if code["fail"] else 0
code = {"fail": False}
H["subprocess"].Popen = FakeP
out = io.StringIO()
try:
    with contextlib.redirect_stdout(out): H["cmd_run"]("kofi")
except SystemExit as x: rc = x.code
res = json.loads(out.getvalue().strip().splitlines()[-1][7:])
check(rc == 0 and res["sent_files"] == 1 and res["sent_bytes"] == 3000000 and res["deleted"] == 1 and res["total_bytes"] == 3001500, f"numbers {res}")
check("--delete" in runs[-1] and runs[-1][-2] == src + "/" and runs[-1][-1] == "backups@backup.example.com:./", f"mirror {runs[-1][-3:]}")
check("sent adminpanel-backup-20261204-030000.tar.gz" in out.getvalue() and "removed there adminpanel-backup-20261120-030000.tar.gz" in out.getvalue(), "lines in words")
call("cmd_set", stdin=json.dumps({"mirror": False}))
with contextlib.redirect_stdout(io.StringIO()):
    try: H["cmd_run"]("kofi")
    except SystemExit: pass
check("--delete" not in runs[-1], "no removal without mirror")
code["fail"] = True
out = io.StringIO()
with contextlib.redirect_stdout(out):
    try: H["cmd_run"]("kofi")
    except SystemExit as x: rc = x.code
res = json.loads(out.getvalue().strip().splitlines()[-1][7:])
check(rc == 1 and "not the one you trusted" in res["error"], f"a changed host key in words: {res}")
check(len(json.load(open(H["HIST"]))) == 3 and call("cmd_status")["last_ok"] > 0, "history and last good copy")
check("refused this server's key" in H["_error"]("x@y: Permission denied (publickey)."), "permission words")
check("rrsync is not on" in H["_error"]("sh: 1: rrsync: not found"), "rrsync missing words")
call("cmd_forget"); check(not os.path.exists(H["KNOWN"]), "forget")
check(call("cmd_test")[0] == "REFUSED", "nothing without a trusted key")
call("cmd_trust", "backup.example.com", "2222", FP)
call("cmd_set", stdin=json.dumps({"host": "new.example.com"}))
check(not os.path.exists(H["KNOWN"]), "another server: its key must be compared again")

# the routes, the daily copy, the alerts
import offsite as OS, roles
logs = []
OS.audit = lambda *a, **k: logs.append((a[2], k))
state = {"config": {"enabled": True, "host": "backup.example.com", "port": 2222, "user": "backups", "path": "/home/backups/web1", "hour": 3, "mirror": True,
                    "bwlimit_kb": 0, "rrsync": True}, "trusted": {"key_type": "ssh-ed25519", "fingerprint": FP}, "last": {}, "last_ok": 0, "running": False, "history": []}
hc = []
def fh(*a, stdin=None, timeout=120):
    hc.append((a, stdin))
    if a[0] == "status": return json.loads(json.dumps(state))
    if a[0] == "set": return json.loads(stdin)
    if a[0] == "trust": return {"key_type": "ssh-ed25519", "fingerprint": a[3]}
    return {"ok": True}
OS.helper = fh
from fastapi import FastAPI
from fastapi.testclient import TestClient
from auth import current_user
app = FastAPI(); app.include_router(OS.router); app.dependency_overrides[current_user] = lambda: "boss"
cl = TestClient(app)
r = cl.put("/api/backup/offsite", json={"enabled": True, "host": " backup.example.com ", "port": 2222, "user": "backups", "path": "/home/backups/web1"})
check(r.status_code == 200 and json.loads(hc[-1][1])["host"] == "backup.example.com" and logs[-1][0] == "offsite_settings", "save, audited")
check(cl.post("/api/backup/offsite/trust", json={"fingerprint": "nope"}).status_code == 422, "a fingerprint only")
cl.post("/api/backup/offsite/trust", json={"fingerprint": FP})
check(hc[-1][0] == ("trust", "backup.example.com", "2222", FP) and logs[-1][0] == "offsite_trust", "trust the saved server")
lt = time.localtime()
check(OS.due(state, time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday, 3, 5, 0, 0, 0, -1))), "due at its hour")
check(not OS.due(state, time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday, 2, 5, 0, 0, 0, -1))), "not before")
check(not OS.due(dict(state, last={"t": int(time.time())}), time.time() if lt.tm_hour >= 3 else time.time() + 0), "once a day")
check(not OS.due(dict(state, trusted=None)) and not OS.due(dict(state, config=dict(state["config"], enabled=False))), "not untrusted or off")
state["last"] = {"t": int(time.time()), "ok": False, "error": "Could not reach the other server: timed out"}
state["last_ok"] = int(time.time()) - 3 * 86400
al = OS.alerts()
check([a["id"] for a in al] == ["offsite:failed", "offsite:stale"] and all(a["kind"] == "offsite" for a in al) and "timed out" in al[0]["detail"], f"alerts {al}")
import mobileevents
check(mobileevents.classify(al[0])[0] == "backup_offsite_failed", "the phone's type")
state["config"]["enabled"] = False; check(OS.alerts() == [], "off: no alerts")
for role in ("operator", "viewer"):
    check(roles.decide(role, "GET", "/api/backup/offsite") is not None, role + " refused")
check(roles.decide("admin", "PUT", "/api/backup/offsite", phone=True) is not None and roles.decide("admin", "PUT", "/api/backup/offsite") is None, "administrators, not phones")
b = open("packaging/build.sh").read()
import re as _re
check("rsync," in b.split("Depends:")[1].split("\n")[0] and "offsite" in _re.search(r"HELPERS=\(([^)]*)\)", b).group(1).split(), "rsync installed with the package, helper packaged")
sc = open("packaging/files/usr/sbin/adminpanel-selfcheck").read()
check("rsync:rsync" in sc and "adminpanel-offsite check" in sc and "adminpanel-offsite" in open("packaging/debian/postrm").read(), "self-check and removal")
check("adminpanel-offsite run *" in open("packaging/files/usr/share/adminpanel/sudoers/adminpanel-offsite").read(), "sudo rule")
h, js = open("static/backups.html").read(), open("static/page/backups.js").read()
check('id="offsite"' in h and '"/api/backup/offsite/trust"' in js and "rrsync -wo" in h, "the page")
print("OK" if not fails else f"{len(fails)} failed")
sys.exit(1 if fails else 0)
