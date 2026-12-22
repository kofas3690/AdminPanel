"""Container and stack backups (6.92.0): with Docker stood in for and real files and tar:
  * a container's bind folders and named volumes (and a stack's own folder) are saved with a manifest; Docker's
    socket, single files and system folders are left out and said; what ran is stopped while it is copied and started
    again, also when the copy fails; the newest 10 are kept; the server backup's own files are not touched;
  * putting back: what is there is moved aside (nothing deleted), the data comes back with its contents, the
    containers are stopped meanwhile and started again; a failed extract puts everything back as it was;
  * an archive that names a system folder, or holds anything outside the folders it names, is refused;
  * the routes (administrators only), the pages, the sudo rules."""
import io, contextlib, json, os, sys, tarfile, tempfile, time, types
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, os.getcwd())
fails = []
def check(c, m):
    if not c:
        fails.append(m); print("FAIL", m)

class Died(Exception):
    def __init__(self, msg, code): super().__init__(msg); self.code = code
src = open("packaging/live/sbin/adminpanel-backup").read()
H = {"__name__": "helper"}
exec(compile(src.rstrip()[: -len("main()")], "adminpanel-backup", "exec"), H)
H["die"] = lambda msg, code=2: (_ for _ in ()).throw(Died(msg, code))
root = tempfile.mkdtemp(prefix="cb-")
dest, state, vols, stacks = (os.path.join(root, x) for x in ("dest", "state", "volumes", "stacks"))
for x in (dest, state, vols, stacks):
    os.makedirs(x)
H.update(MIN_FREE=1024 * 1024, RESTORE_MARGIN=1024 * 1024,   # 7.9.80: the test machine's own free space is not what is tested here
         LOCAL_DEST=dest, STATE=state, CLOCK=state + "/cbackup.lock", CONF=state + "/backup.json", VOL_ROOT=vols, STACKS_DIR=stacks)
# tar as an ordinary user cannot give files to other owners: the test leaves those two flags out (root keeps them)
shim = os.path.join(root, "tar"); open(shim, "w").write('#!/bin/sh\nfor a; do shift; case "$a" in --same-owner|--numeric-owner) ;; *) set -- "$@" "$a";; esac; done\nexec /usr/bin/tar "$@"\n')
os.chmod(shim, 0o755)
H["TAR"] = shim if os.getuid() != 0 else "/usr/bin/tar"

# the data of an app: a bind folder, a named volume, Docker's socket (a file), a system folder
app = os.path.join(root, "srv", "apps", "wiki", "config"); os.makedirs(app)
open(os.path.join(app, "settings.ini"), "w").write("title=My wiki\n")
os.makedirs(os.path.join(app, "sub")); open(os.path.join(app, "sub", "notes.txt"), "w").write("first\n")
vdata = os.path.join(vols, "wiki_db", "_data"); os.makedirs(vdata)
open(os.path.join(vdata, "ibdata1"), "wb").write(b"\x00db-pages" * 1000)
sock = os.path.join(root, "docker.sock"); open(sock, "w").write("")
CID = "a" * 64
state_ = {"running": True, "calls": []}
def inspect_item(cid=CID, name="wiki", project=""):
    return {"Id": cid, "Name": "/" + name, "State": {"Running": state_["running"]}, "Config": {"Image": "lscr.io/linuxserver/bookstack:latest",
            "Labels": {"com.docker.compose.project": project} if project else {}},
            "Mounts": [{"Type": "bind", "Source": app, "Destination": "/config"},
                       {"Type": "volume", "Name": "wiki_db", "Source": vdata, "Destination": "/var/lib/mysql"},
                       {"Type": "bind", "Source": sock, "Destination": "/var/run/docker.sock"},
                       {"Type": "bind", "Source": "/etc", "Destination": "/host-etc"},
                       {"Type": "tmpfs", "Source": "", "Destination": "/tmp"}]}
def fake_docker(*a, timeout=180):
    state_["calls"].append(a)
    ok = lambda o="": types.SimpleNamespace(returncode=0, stdout=o, stderr="")
    if a[0] == "inspect":
        return ok(json.dumps([inspect_item(project="blog" if a[-1] != "wiki" else "")]))
    if a[:2] == ("ps", "-aq"):
        return ok(CID + "\n" if "blog" in a[-1] else "")
    if a[0] in ("stop", "start"):
        return ok()
    if a[:2] == ("volume", "inspect"):
        return ok(vdata + "\n" if "--format" in a else "[]")
    return ok()
H["docker"] = fake_docker
def run(fn, *a):
    o = io.StringIO()
    try:
        with contextlib.redirect_stdout(o):
            fn(*a)
        return o.getvalue(), 0
    except Died as e:
        return o.getvalue() + str(e), e.code

# saving
open(os.path.join(dest, "adminpanel-backup-20261201-030000.tar.gz"), "w").write("the server backup")
out, code = run(H["cmd_cbackup"], "container", "wiki", "1", "boss")
check(code == 0 and "RESULT " in out, f"backup: {code} {out[-400:]}")
res = json.loads(out.split("RESULT ", 1)[1].splitlines()[0])
f = res["file"]
check(H["CFILE_RE"].fullmatch(f) and f.startswith("adminpanel-ctr--container--wiki--"), f"its name: {f}")
check(any("docker.sock" in x for x in res["skipped"]) and any("/etc" in x and "system" in x for x in res["skipped"]), f"left out and said: {res['skipped']}")
check(("stop", "-t", "60", CID) in state_["calls"] and ("start", CID) in state_["calls"], "stopped while copied, started again")
with tarfile.open(os.path.join(dest, f)) as t:
    names = t.getnames()
    man = json.load(t.extractfile("adminpanel-manifest.json"))
check(app.lstrip("/") + "/settings.ini" in names and vdata.lstrip("/") + "/ibdata1" in names and not any("etc/" in n[:4] for n in names), f"what is inside: {names[:6]}")
check(man["kind"] == "container" and man["name"] == "wiki" and [m["type"] for m in man["mounts"]] == ["bind", "volume"] and man["stopped"], f"manifest: {man}")
check(oct(os.stat(os.path.join(dest, f)).st_mode & 0o777) == "0o600", "only root can read it")
state_["calls"].clear(); state_["running"] = False
out, code = run(H["cmd_cbackup"], "container", "wiki", "1", "boss")
check(code == 0 and not any(c[0] in ("stop", "start") for c in state_["calls"]), "a stopped container is not started")
state_["running"] = True; state_["calls"].clear()
out, code = run(H["cmd_cbackup"], "container", "wiki", "0", "boss")
check(code == 0 and not any(c[0] == "stop" for c in state_["calls"]), "without stopping: copied while it runs")
# a failing copy still starts it again
real_tar = H["TAR"]; H["TAR"] = "/bin/false"; state_["calls"].clear()
out, code = run(H["cmd_cbackup"], "container", "wiki", "1", "boss")
check(code == 1 and ("start", CID) in state_["calls"] and not any(n.endswith(".partial") for n in os.listdir(dest)), f"a failed copy: started again, nothing left: {out[-200:]}")
H["TAR"] = real_tar
# keep 10
for i in range(12):
    open(os.path.join(dest, f"adminpanel-ctr--container--wiki--20260101-0000{i:02d}.tar.gz"), "w").write("old")
time.sleep(1)
out, code = run(H["cmd_cbackup"], "container", "wiki", "1", "boss")
mine = [n for n in os.listdir(dest) if n.startswith("adminpanel-ctr--container--wiki--")]
check(len(mine) == 10 and os.path.exists(os.path.join(dest, "adminpanel-backup-20261201-030000.tar.gz")), f"the newest 10 kept, the server backup untouched: {len(mine)}")
newest = sorted(mine)[-1]
# 6.94.0: how many are kept can be chosen (1 to 60)
time.sleep(1)
out, code = run(H["cmd_cbackup"], "container", "wiki", "1", "boss", "3")
mine = sorted(n for n in os.listdir(dest) if n.startswith("adminpanel-ctr--container--wiki--"))
check(code == 0 and len(mine) == 3 and newest in mine, f"keep 3: {len(mine)} {out[-200:]}")
newest = mine[-1]
for bad in ("0", "61", "x", "1;"):
    check(run(H["cmd_cbackup"], "container", "wiki", "1", "boss", bad)[1] == 2, f"keep {bad} refused")
# a stack: its own folder too
os.makedirs(os.path.join(stacks, "blog")); open(os.path.join(stacks, "blog", "compose.yaml"), "w").write("services: {}\n")
out, code = run(H["cmd_cbackup"], "stack", "blog", "1", "boss")
sf = json.loads(out.split("RESULT ", 1)[1].splitlines()[0])["file"] if code == 0 else ""
with tarfile.open(os.path.join(dest, sf)) as t:
    sman = json.load(t.extractfile("adminpanel-manifest.json"))
check(code == 0 and [m["type"] for m in sman["mounts"]] == ["bind", "volume", "stack"], f"a stack: its folder too: {sman['mounts'] if code == 0 else out}")
for kind, name in (("container", "../x"), ("stack", "Blog"), ("thing", "x")):
    check(run(H["cmd_cbackup"], kind, name, "1", "boss")[1] == 2, f"odd names refused: {kind} {name}")
# the list
out, _ = run(H["cmd_clist"])
lst = json.loads(out)
check(lst["connected"] and all(H["CFILE_RE"].fullmatch(b["file"]) for b in lst["backups"]) and {b["kind"] for b in lst["backups"]} == {"container", "stack"}
      and not any(b["file"].startswith("adminpanel-backup-") for b in lst["backups"]), "listed: only container and stack backups")

# putting back
open(os.path.join(app, "settings.ini"), "w").write("title=BROKEN\n"); open(os.path.join(app, "new.txt"), "w").write("made later")
open(os.path.join(vdata, "ibdata1"), "wb").write(b"broken")
state_["running"] = True; state_["calls"].clear()
out, code = run(H["cmd_crestore"], newest, "boss")
check(code == 0, f"restore: {out[-300:]}")
check(open(os.path.join(app, "settings.ini")).read() == "title=My wiki\n" and open(os.path.join(app, "sub", "notes.txt")).read() == "first\n"
      and not os.path.exists(os.path.join(app, "new.txt")) and open(os.path.join(vdata, "ibdata1"), "rb").read() == b"\x00db-pages" * 1000, "the data is back as it was")
aside = [n for n in os.listdir(os.path.dirname(app)) if n.startswith("config.before-restore-")]
check(len(aside) == 1 and open(os.path.join(os.path.dirname(app), aside[0], "settings.ini")).read() == "title=BROKEN\n"
      and os.path.exists(os.path.join(os.path.dirname(app), aside[0], "new.txt")), "what was there is kept aside, not deleted")
check(("stop", "-t", "60", CID) in state_["calls"] and ("start", CID) in state_["calls"], "stopped meanwhile, started again")
check("delete it when all is well" in out, "says where the old data is")
# a failed extract puts everything back
before = open(os.path.join(app, "settings.ini")).read()
H["TAR"] = os.path.join(root, "tar-fails"); open(H["TAR"], "w").write('#!/bin/sh\ncase "$*" in *-xzpf*) exit 2;; *) exec ' + real_tar + ' "$@";; esac\n'); os.chmod(H["TAR"], 0o755)
state_["calls"].clear()
out, code = run(H["cmd_crestore"], newest, "boss")
check(code == 1 and "back as it was" in out and open(os.path.join(app, "settings.ini")).read() == before and ("start", CID) in state_["calls"], f"failed: as it was: {out[-200:]}")
H["TAR"] = real_tar

# changed archives are refused
def forge(fname, manifest, members):
    p = os.path.join(dest, fname)
    with tarfile.open(p, "w:gz") as t:
        b = json.dumps(manifest).encode(); ti = tarfile.TarInfo("adminpanel-manifest.json"); ti.size = len(b); t.addfile(ti, io.BytesIO(b))
        for m, data in members:
            ti = tarfile.TarInfo(m); ti.size = len(data); t.addfile(ti, io.BytesIO(data))
    return fname
bad1 = forge("adminpanel-ctr--container--wiki--20990101-000001.tar.gz", {"kind": "container", "name": "wiki", "mounts": [{"type": "bind", "source": "/etc/ssh"}]},
             [("etc/ssh/sshd_config", b"PermitRootLogin yes\n")])
out, code = run(H["cmd_crestore"], bad1, "boss")
check(code == 1 and "may not write to" in out, f"a system folder in the manifest: refused: {out[-150:]}")
bad2 = forge("adminpanel-ctr--container--wiki--20990101-000002.tar.gz", {"kind": "container", "name": "wiki", "mounts": [{"type": "bind", "source": app}]},
             [(app.lstrip("/") + "/ok.txt", b"x"), ("etc/cron.d/evil", b"* * * * * root sh\n")])
out, code = run(H["cmd_crestore"], bad2, "boss")
check(code == 1 and "outside the folders it names" in out and not os.path.exists("/etc/cron.d/evil"), f"something outside: refused: {out[-150:]}")
bad3 = forge("adminpanel-ctr--container--wiki--20990101-000003.tar.gz", {"kind": "stack", "name": "other", "mounts": []}, [])
check(run(H["cmd_crestore"], bad3, "boss")[1] == 1, "a manifest that does not match its name")
check(run(H["cmd_crestore"], "../../etc/passwd", "boss")[1] == 2 and run(H["cmd_cdelete"], "adminpanel-backup-20261201-030000.tar.gz")[1] == 2,
      "only container backups, by name")
out, code = run(H["cmd_cdelete"], bad1)
check(code == 0 and not os.path.exists(os.path.join(dest, bad1)), "delete")
check(H["data_path_ok"]("/srv/apps/x/config") and not H["data_path_ok"]("/etc") and not H["data_path_ok"]("/var/lib/adminpanel/x") and not H["data_path_ok"]("/srv")
      and not H["data_path_ok"]("/srv/apps/../../etc") and not H["data_path_ok"]("relative"), "which folders may be saved and put back")
sud = open("packaging/files/usr/share/adminpanel/sudoers/adminpanel-backup").read()
check("adminpanel-backup cbackup *," in sud and "adminpanel-backup clist," in sud and "adminpanel-backup cdelete *," in sud and sud.rstrip().endswith("adminpanel-backup crestore *"), "sudo rules")

# the routes
from fastapi.testclient import TestClient
from argon2 import PasswordHasher
import auth, cbackups, containers
ph = PasswordHasher()
auth.save_users({"boss": {"hash": ph.hash("Boss!pass123"), "totp": "x"}, "op": {"hash": ph.hash("Op!pass12345"), "totp": "x", "role": "operator"}})
auth.check_totp = lambda u, s, c: c.isdigit() and len(c) == 6
LIST = {"connected": True, "dest": "local", "backups": [{"file": "adminpanel-ctr--container--wiki--20261203-210000.tar.gz", "kind": "container", "name": "wiki", "when": 1, "size": 5},
                                                         {"file": "adminpanel-ctr--stack--blog--20261203-210000.tar.gz", "kind": "stack", "name": "blog", "when": 1, "size": 5}]}
cbackups._run = lambda *a, timeout=120: types.SimpleNamespace(stdout=json.dumps(LIST) if a[0] == "clist" else "deleted", returncode=0)
started = []
def fake_worker(j, args, ip, event, target):
    started.append(args); containers._feed(j, "Saved"); containers._finish(j, True, "", {"file": "x"})
cbackups._worker = fake_worker
from app import app
web = TestClient(app, base_url="https://testserver", client=("203.0.113.7", 4444))
assert web.post("/api/login", json={"username": "boss", "password": "Boss!pass123", "code": "123456"}).status_code == 200
op = TestClient(app, base_url="https://testserver", client=("203.0.113.8", 4444))
assert op.post("/api/login", json={"username": "op", "password": "Op!pass12345", "code": "123456"}).status_code == 200
check([b["name"] for b in web.get("/api/containers/backups?kind=stack&name=blog").json()["backups"]] == ["blog"], "the list for one stack")
check(op.get("/api/containers/backups").status_code == 403 and op.post("/api/containers/backups/run", json={"kind": "container", "name": "wiki"}).status_code == 403,
      "administrators only")
r = web.post("/api/containers/backups/run", json={"kind": "container", "name": "wiki", "stop": False})
check(r.status_code == 200 and started[-1] == ("cbackup", "container", "wiki", "0", "boss", "10"), f"run: {started}")
check(web.post("/api/containers/backups/run", json={"kind": "stack", "name": "Bad Name"}).status_code == 400, "odd names")
r = web.post("/api/containers/backups/restore", json={"file": "adminpanel-ctr--stack--blog--20261203-210000.tar.gz"})
check(r.status_code == 200 and started[-1] == ("crestore", "adminpanel-ctr--stack--blog--20261203-210000.tar.gz", "boss"), "restore")
check(web.post("/api/containers/backups/restore", json={"file": "../adminpanel-backup-20261201-030000.tar.gz"}).status_code == 422, "only container backups")
check(web.post("/api/containers/backups/delete", json={"file": "adminpanel-ctr--stack--blog--20261203-210000.tar.gz"}).status_code == 200, "delete")

# the pages
cj, sj, ch = open("static/page/container.js").read(), open("static/page/stacks.js").read(), open("static/compose.html").read()
check('["backups", "Backups"]' in cj and '"/api/containers/backups/run"' in cj and '"/api/containers/backups/restore"' in cj and 'id="tab-backups"' in open("static/container.html").read(),
      "the container page's Backups tab")
check("openBackups(s.name)" in sj and 'kind: "stack"' in sj and 'id="sbak"' in ch, "the stack's Backups")
check("cbackups" in open("packaging/build.sh").read(), "packaged")

print("OK" if not fails else f"{len(fails)} failed")
sys.exit(1 if fails else 0)
