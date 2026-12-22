"""Getting a backup back from the other server (7.1.0): a separate restore key that the other server accepts read only
(rrsync -ro) while the copy key stays write-only; the list of backups there; bringing one back into the backup place, never
over a file that is here, only as the one whole compressed file that was listed, through a new folder; the routes
(administrators only, audited), the alert for a restore key kept over a day, the phone's event, the page and the sudo rule.
The real thing was run against an SSH server: the restore key could list and read, but not write, run a shell or leave the
folder, and the copy key still could not read back."""
import gzip, io, json, os, sys, tempfile, contextlib, types, time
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
             ("LAST", base + "/last.json"), ("HIST", base + "/history.json"), ("LOCK", base + "/run.lock"),
             ("RKEY", base + "/restore_ed25519"), ("FETCHED", base + "/fetched.json"),
             ("FETCH_HEADROOM", 1024 * 1024)):      # 7.9.80: the test machine's own free space is not what is tested here
    H[k] = v
dest = os.path.join(d, "backups"); os.makedirs(dest)
GOOD = gzip.compress(os.urandom(3000), 1)
open(os.path.join(dest, "adminpanel-backup-20261205-030000.tar.gz"), "wb").write(GOOD)
LIST = ["drwx------          4,096 2026/12/04 03:00:05 .",
        f"-rw------- {len(GOOD):>14,} 2026/12/04 03:00:00 adminpanel-backup-20261204-030000.tar.gz",
        f"-rw------- {len(GOOD):>14,} 2026/12/05 03:00:00 adminpanel-backup-20261205-030000.tar.gz",
        f"-rw------- {len(GOOD):>14,} 2026/12/05 02:00:00 adminpanel-ctr--stack--wiki--20261205-020000.tar.gz",
        "-rw-r--r--            120 2026/12/01 10:00:00 notes-by-hand.txt",
        "lrwxrwxrwx              4 2026/12/01 10:00:00 adminpanel-backup-20261201-030000.tar.gz",
        "drwx------          4,096 2026/12/04 03:00:05 .adminpanel-partial"]
calls, listing = [], {"rc": 0, "err": ""}
def fakerun(args, **k):
    calls.append(args)
    ok = lambda out="": types.SimpleNamespace(returncode=0, stdout=out, stderr="")
    if args[0] == H["KEYGEN"] and "-f" in args:
        open(args[-1], "w").write("PRIVATE"); open(args[-1] + ".pub", "w").write(f"ssh-ed25519 AAAA{os.path.basename(args[-1])} {args[args.index('-C') + 1]}\n"); return ok()
    if args[0] == H["KEYGEN"] and args[1] == "-lf":
        return ok("256 SHA256:" + "A" * 43 + " no comment (ED25519)\n")
    if args[0] == H["RSYNC"] and "--list-only" in args:
        return types.SimpleNamespace(returncode=listing["rc"], stdout="\n".join(LIST) + "\n", stderr=listing["err"])
    if args[0] == H["BACKUP"]:
        return ok(json.dumps({"dest_ready": True, "dest_path": dest}))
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
call("cmd_set", stdin=json.dumps({"host": "backup.example.com", "port": 2222, "user": "backups", "path": "/home/backups/web1"}))
os.makedirs(base, exist_ok=True); open(H["KNOWN"], "w").write("[backup.example.com]:2222 ssh-ed25519 AAAAC3x\n")
# the restore key: separate, read only, made only when asked
st = call("cmd_status")
check(st["restore_key"] == "" and st["restore_line"] == "" and st["restore_key_t"] == 0 and st["fetched"] == [], "no restore key until asked")
check(call("cmd_list")[0] == "REFUSED", "no list without it")
k = call("cmd_rkey", "make")
check(k["restore_line"].startswith('command="rrsync -ro /home/backups/web1",restrict ssh-ed25519 AAAArestore_ed25519 adminpanel-restore@'), f"read-only line {k}")
st = call("cmd_status")
check(st["authorized_keys_line"].startswith('command="rrsync -wo /home/backups/web1"') and "id_ed25519" in st["authorized_keys_line"], "the copy key stays write-only")
check(st["restore_key"] != st["public_key"] and st["restore_key_t"] > 0, "two different keys")
check(oct(os.stat(H["RKEY"]).st_mode)[-3:] == "600", "restore key root only")
# the list: backups only, read with the restore key, and which are here
L = call("cmd_list")
check([f["name"] for f in L["files"]] == ["adminpanel-backup-20261204-030000.tar.gz", "adminpanel-backup-20261205-030000.tar.gz",
                                         "adminpanel-ctr--stack--wiki--20261205-020000.tar.gz"], f"only backups, no links or other files {L}")
check([f["here"] for f in L["files"]] == [False, True, False] and [f["kind"] for f in L["files"]] == ["server", "server", "container"], "here and kind")
check(L["files"][0]["size"] == len(GOOD) and L["files"][0]["t"] == int(time.mktime((2026, 12, 4, 3, 0, 0, 0, 0, -1))), "size and time")
la = [c for c in calls if c[0] == H["RSYNC"]][-1]
e = la[la.index("-e") + 1]
check("-i " + H["RKEY"] in e and "-i " + H["KEY"] + " " not in e and "StrictHostKeyChecking=yes" in e and la[-1] == "backups@backup.example.com:./", f"read with the restore key {la}")
listing.update(rc=255, err="backups@backup.example.com: Permission denied (publickey).")
r = call("cmd_list"); check(r[0] == "REFUSED" and "restore key's line shown in step 5" in r[2], f"words when its line is missing {r}")
listing.update(rc=0, err="")
# bringing one back
mode = {"m": "good"}
runs = []
class FakeP:
    def __init__(self, a, **k):
        runs.append(a); tmp = a[-1]; name = a[-2].rsplit("/", 1)[1]
        check(os.path.dirname(tmp.rstrip("/")) == dest and os.path.basename(tmp.rstrip("/")).startswith(".adminpanel-fetch-"), "a new folder in the backup place")
        m = mode["m"]
        if m in ("good", "race"):
            open(tmp + name, "wb").write(GOOD)
            if m == "race": open(os.path.join(dest, name), "wb").write(b"theirs")
        elif m == "other": open(tmp + "evil.sh", "wb").write(GOOD)
        elif m == "two": open(tmp + name, "wb").write(GOOD); open(tmp + "x", "w").write("x")
        elif m == "short": open(tmp + name, "wb").write(GOOD[:-5])
        elif m == "notgz": open(tmp + name, "wb").write(b"PK" + GOOD[2:])
        elif m == "link": os.symlink("/etc/passwd", tmp + name)
        self.rc = 23 if m == "fail" else 0
        self.stdout = iter([f"          0   0%    0.00kB/s    0:00:00\n", f"      {len(GOOD):,} 100%  683.59kB/s    0:00:00 (xfr#1, to-chk=0/1)\n"] +
                           (["rsync: [sender] link_stat \"x\" failed: No such file or directory (2)\n"] if m == "fail" else []))
    def wait(self): return self.rc
H["subprocess"].Popen = FakeP
def fetch(name, by="boss"):
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out): H["cmd_fetch"](name, by)
    except SystemExit as x: rc = x.code
    except Refused as x: return ("REFUSED", x.code, str(x)), ""
    lines = out.getvalue().strip().splitlines()
    return (rc, json.loads(lines[-1][7:])), out.getvalue()
N = "adminpanel-backup-20261204-030000.tar.gz"
(rc, res), text = fetch(N)
f = os.path.join(dest, N)
check(rc == 0 and res["ok"] and res["size"] == len(GOOD) and open(f, "rb").read() == GOOD and oct(os.stat(f).st_mode)[-3:] == "600", f"brought back {res}")
check("100%" in text and "is back" in text, "progress in words")
a = runs[-1]
check("-i " + H["RKEY"] in a[a.index("-e") + 1] and a[-2] == "backups@backup.example.com:./" + N and "-r" not in a and "--delete" not in a, f"one file, with the restore key {a}")
check(not [x for x in os.listdir(dest) if x.startswith(".adminpanel-fetch-")], "no folder left behind")
(rc, res), _ = fetch(N); check(rc == 1 and "is here already" in res["error"] and len(runs) == 1, "never over a file that is here")
for bad in ("notes-by-hand.txt", "../adminpanel-backup-1.tar.gz", "adminpanel-backup-1.tar.gz/x", "-e.tar.gz", "adminpanel-ctr--a/../b.tar.gz"):
    check(fetch(bad)[0][0] == "REFUSED", f"refused {bad}")
check(fetch(N, "bad user;")[0][0] == "REFUSED", "a plain name for who")
(rc, res), _ = fetch("adminpanel-backup-20990101-000000.tar.gz"); check(rc == 1 and "not on the other server" in res["error"], "only what is listed")
C = "adminpanel-ctr--stack--wiki--20261205-020000.tar.gz"
for m, words in (("other", "something else"), ("two", "something else"), ("link", "something else"), ("short", "not the size"), ("notgz", "not a compressed"),
                 ("fail", "No such file"), ("race", "appeared here meanwhile")):
    mode["m"] = m
    (rc, res), _ = fetch(C)
    check(rc == 1 and words in res["error"], f"{m}: {res['error']}")
    if m == "race":
        check(open(os.path.join(dest, C), "rb").read() == b"theirs", "the file that appeared is kept")
        os.unlink(os.path.join(dest, C))
    else:
        check(not os.path.exists(os.path.join(dest, C)), f"{m}: nothing kept")
    check(not [x for x in os.listdir(dest) if x.startswith(".adminpanel-fetch-")], f"{m}: no folder left behind")
check(not os.path.exists(os.path.join(dest, "evil.sh")) and os.path.exists("/etc/passwd"), "nothing else lands")
H["shutil"].disk_usage = lambda p: types.SimpleNamespace(free=100)
mode["m"] = "good"; (rc, res), _ = fetch(C); check(rc == 1 and "Not enough free space" in res["error"], "free space first")
import shutil as _sh; H["shutil"].disk_usage = _sh.disk_usage
fd = os.open(H["LOCK"], os.O_RDWR | os.O_CREAT); import fcntl; fcntl.flock(fd, fcntl.LOCK_EX)
check(fetch(C)[0][0] == "REFUSED", "not while a copy runs"); os.close(fd)
st = call("cmd_status")
allf = json.load(open(H["FETCHED"]))
check(len(st["fetched"]) == 10 and st["fetched"][0]["name"] == C and [x for x in allf if x["ok"]][0]["name"] == N, "what was brought back, newest first")
call("cmd_rkey", "forget")
check(not os.path.exists(H["RKEY"]) and not os.path.exists(H["RKEY"] + ".pub") and os.path.exists(H["KEY"]) and call("cmd_status")["restore_key"] == "", "forget the restore key only")

# the routes, the alert, the phone's event
import offsite as OS, roles
logs = []
OS.audit = lambda *a, **k: logs.append((a[2], k))
state = {"config": {"enabled": False, "host": "backup.example.com", "port": 2222, "user": "backups", "path": "/home/backups/web1", "hour": 3, "mirror": True,
                    "bwlimit_kb": 0, "rrsync": True}, "trusted": {"key_type": "ssh-ed25519", "fingerprint": "SHA256:" + "A" * 43}, "last": {}, "last_ok": 0,
         "running": False, "history": [], "restore_key": "", "restore_key_t": 0, "fetched": []}
hc = []
def fh(*a, stdin=None, timeout=120):
    hc.append(a)
    if a[0] == "status": return json.loads(json.dumps(state))
    if a == ("rkey", "make"): state.update(restore_key="ssh-ed25519 AAAAR", restore_key_t=int(time.time())); return {"restore_key": "ssh-ed25519 AAAAR", "restore_line": "x"}
    if a == ("rkey", "forget"): state.update(restore_key="", restore_key_t=0); return {"ok": True}
    if a[0] == "list": return {"files": [], "dest_ready": True, "dest_path": "/b"}
    return {"ok": True}
OS.helper = fh
class FP2:
    def __init__(self, a, **k):
        runs.append(a)
        self.stdout = iter(["Bringing back x\n", "100% (1MB/s)\n", "Done: it is back\n", "RESULT " + json.dumps({"ok": True, "name": a[-2], "size": 5}) + "\n"])
    def wait(self, timeout=None): return 0
OS.subprocess = types.SimpleNamespace(Popen=FP2, PIPE=-1, STDOUT=-2, DEVNULL=-3, run=None, TimeoutExpired=Exception)
from fastapi import FastAPI
from fastapi.testclient import TestClient
from auth import current_user
app = FastAPI(); app.include_router(OS.router); app.dependency_overrides[current_user] = lambda: "boss"
cl = TestClient(app)
r = cl.post("/api/backup/offsite/fetch", json={"name": N}); check(r.status_code == 400 and "restore key" in r.text, "no fetch without a restore key")
r = cl.post("/api/backup/offsite/restore-key"); check(r.status_code == 200 and logs[-1][0] == "offsite_restore_key", "make it, audited")
check(cl.get("/api/backup/offsite/remote").json()["dest_ready"] is True and hc[-1] == ("list",), "the list")
for bad in ("notes.txt", "../adminpanel-backup-1.tar.gz", "adminpanel-ctr--a/b.tar.gz", "adminpanel-backup-1.tar.gz\n"):
    check(cl.post("/api/backup/offsite/fetch", json={"name": bad}).status_code in (400, 422), f"route refuses {bad!r}")
r = cl.post("/api/backup/offsite/fetch", json={"name": N}); check(r.status_code == 200, r.text)
import containers
jid = r.json()["job"]
for _ in range(100):
    j = containers.JOBS[jid]
    if j["status"] != "running": break
    time.sleep(0.05)
check(j["status"] == "done" and j["kind"] == "offsite-fetch" and runs[-1][3:] == ["fetch", N, "boss"], f"a job {j['status']} {runs[-1]}")
check(("offsite_fetch", {"target": N, "ok": True, "size": 5}) in logs and not any(l[0] == "offsite_copy" for l in logs), f"audited as a fetch {logs[-1]}")
OS._run["on"] = True; check(cl.post("/api/backup/offsite/fetch", json={"name": N}).status_code == 409, "one at a time with the copy"); OS._run["on"] = False
check(OS.alerts() == [], "a new restore key: no alert")
state["restore_key_t"] = int(time.time()) - 2 * 86400
al = OS.alerts()
check([a["id"] for a in al] == ["offsite:restore-key"] and "remove its line" in al[0]["detail"], f"kept over a day: an alert, even with the daily copy off {al}")
import mobileevents
check(mobileevents.classify(al[0])[:4] == ("backup_restore_key_kept", "backup", None, "backups"), "the phone's type")
check(mobileevents.classify({"kind": "offsite", "id": "offsite:failed"})[0] == "backup_offsite_failed", "the copy's type unchanged")
cl.post("/api/backup/offsite/restore-key/forget"); check(logs[-1][0] == "offsite_restore_key_forget" and OS.alerts() == [], "forget, audited, alert gone")
for role in ("operator", "viewer"):
    for path in ("/api/backup/offsite/remote", "/api/backup/offsite/fetch", "/api/backup/offsite/restore-key"):
        check(roles.decide(role, "POST", path) is not None, f"{role} refused {path}")
check(roles.decide("admin", "POST", "/api/backup/offsite/fetch", phone=True) is not None, "not from a phone")
import mobileaudit
check(all(mobileaudit.LABELS.get(k) for k in ("offsite_fetch", "offsite_restore_key", "offsite_restore_key_forget")), "audit names")
check("`backup_restore_key_kept` (since 7.1.0" in open("docs/mobile-api-v1.md").read(), "the contract names the event")
sr = open("packaging/files/usr/share/adminpanel/sudoers/adminpanel-offsite").read()
check(all(x in sr for x in ("adminpanel-offsite rkey make,", "adminpanel-offsite rkey forget,", "adminpanel-offsite list,", "adminpanel-offsite fetch *")), "sudo rule")
h, js = open("static/backups.html").read(), open("static/page/backups.js").read()
check('id="orkmake"' in h and "rrsync -ro" in h and '"/api/backup/offsite/fetch"' in js and '"/api/backup/offsite/remote"' in js and "restore-key/forget" in js, "the page")
print("OK" if not fails else f"{len(fails)} failed")
sys.exit(1 if fails else 0)
