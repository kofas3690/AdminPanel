"""Stacks, part two (6.78.0): each stack's containers in the list, the log of all its services (lines and a start time,
for following it), and Update (`compose pull`, then `up -d`; nothing changed when a download fails). The routes
(administrators only), the audit log, the sudo rule and the page."""
import io, contextlib, json, os, sys, tempfile, time, types
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, os.getcwd())
fails = []
def check(c, m):
    if not c:
        fails.append(m); print("FAIL", m)

src = open("packaging/live/sbin/adminpanel-stacks").read()
H = {"__name__": "helper"}
exec(compile(src.rstrip()[: -len("main()")], "adminpanel-stacks", "exec"), H)
class Refused(Exception):
    pass
H["die"] = lambda msg, code=2: (_ for _ in ()).throw(Refused(msg))
base = os.path.join(d, "stacks"); H["BASE"] = base
os.makedirs(os.path.join(base, "media")); open(os.path.join(base, "media", "compose.yaml"), "w").write("services:\n  jellyfin:\n    image: jellyfin/jellyfin\n")
A_, B_, C_ = "a" * 64, "b" * 64, "c" * 64
calls = []
def fake(*a, timeout=60, stdin=None):
    calls.append(a)
    ok = lambda out: types.SimpleNamespace(returncode=0, stdout=out, stderr="")
    if a[0] == "ps":
        rows = [{"ID": A_, "Names": "media-jellyfin-1", "State": "running", "Status": "Up 2 hours", "Image": "jellyfin/jellyfin",
                 "Labels": "com.docker.compose.project=media,com.docker.compose.service=jellyfin"},
                {"ID": B_, "Names": "media-db-1", "State": "exited", "Status": "Exited (0)", "Image": "postgres:17",
                 "Labels": "com.docker.compose.service=db,com.docker.compose.project=media"},
                {"ID": C_, "Names": "other-x-1", "State": "running", "Status": "Up", "Image": "nginx", "Labels": "com.docker.compose.project=other"}]
        return ok("\n".join(json.dumps(r) for r in rows))
    if a[:2] == ("compose", "ls"):
        return ok(json.dumps([{"Name": "media", "Status": "running(1), exited(1)"}]))
    if "logs" in a:
        return ok("jellyfin-1  | 2026-12-02T10:00:01.5Z started\x1b[0m\ndb-1  | 2026-12-02T10:00:00.1Z ready\n")
    if a[:3] == ("compose", "-p", "media") and "config" in a:
        return ok(json.dumps({"services": {"jellyfin": {"image": "jellyfin/jellyfin"}}}))
    return ok("")
H["docker"] = fake
H["DOCKER"] = sys.executable
def run(fn, *args):
    o = io.StringIO()
    try:
        with contextlib.redirect_stdout(o):
            fn(*args)
        return o.getvalue()
    except Refused as e:
        return "REFUSED " + str(e)
    except SystemExit as e:
        return o.getvalue() + f"EXIT {e.code}"

lst = json.loads(run(H["cmd_list"]))
cs = lst["stacks"][0]["containers"]
check([(c["service"], c["state"]) for c in cs] == [("db", "exited"), ("jellyfin", "running")] and cs[1]["id"] == A_, f"a stack's own containers, by service: {cs}")
out = run(H["cmd_logs"], "media", "1000", "1796032800")
la = next(a for a in calls if "logs" in a)
check(la[-7:] == ("logs", "--no-color", "--timestamps", "--tail", "1000", "--since", "1796032800") and "--project-directory" in la, f"compose logs: {la}")
check("\x1b" not in out and "jellyfin-1  | 2026-12-02T10:00:01.5Z started" in out, f"colours taken out: {out!r}")
for a, why in ((("media", "7"), "lines"), (("media", "100", "x"), "since"), (("nothere",), "no stack"), (("../x",), "stack name")):
    check(why in run(H["cmd_logs"], *a), f"refused log {a}")

# update: pull, then up; a failed pull changes nothing
streamed = []
H["stream"] = lambda args: (streamed.append(args), 1 if FAILPULL[0] and "pull" in args else 0)[1]
FAILPULL = [False]
H["check_text"] = lambda name, text: ([], {})
out = run(H["cmd_up"], "media", True)
check([x[-1] if x[-1] != "--remove-orphans" else "up" for x in streamed] == ["pull", "up"] and out.endswith("EXIT 0"), f"update: pull then up: {streamed} {out}")
streamed.clear(); FAILPULL[0] = True
out = run(H["cmd_up"], "media", True)
check([x[-1] for x in streamed] == ["pull"] and "Nothing was changed" in out and out.endswith("EXIT 1"), f"a failed download changes nothing: {streamed} {out}")
streamed.clear(); FAILPULL[0] = False
run(H["cmd_up"], "media")
check([x[-3:] for x in streamed] == [["up", "-d", "--remove-orphans"]], f"deploy is still only up: {streamed}")
H["check_text"] = lambda name, text: (["a: privileged mode is not offered here"], None)
streamed.clear()
check("fix them in the editor" in run(H["cmd_up"], "media", True) and not streamed, "the file is checked again before an update")
rule = open("packaging/files/usr/share/adminpanel/sudoers/adminpanel-stacks").read()
check("adminpanel-stacks update *," in rule and "adminpanel-stacks logs *," in rule, "the sudo rule")

# ---- routes
import pyotp
from fastapi.testclient import TestClient
from argon2 import PasswordHasher
import auth
ph = PasswordHasher(); sec = pyotp.random_base32()
auth.save_users({"boss": {"hash": ph.hash("Boss!pass123"), "totp": sec},
                 "ops": {"hash": ph.hash("Ops!pass1234"), "totp": sec, "role": "operator"}})
auth.check_totp = lambda u, s_, c: c.isdigit() and len(c) == 6
import paneladmin; paneladmin.check_totp = auth.check_totp
from app import app
def web(u, p):
    cl = TestClient(app, base_url="https://testserver", client=("203.0.113.7", 4444))
    assert cl.post("/api/login", json={"username": u, "password": p, "code": "123456"}).status_code == 200
    return cl
boss, ops = web("boss", "Boss!pass123"), web("ops", "Ops!pass1234")
import compose, audit as AU
fake_sudo = os.path.join(d, "fakesudo")
open(fake_sudo, "w").write('#!/bin/sh\nshift\nshift\necho "$*" >> ' + d + '/sudo.log\ncase "$1" in\n'
                           '  logs) echo "web-1  | 2026-12-02T10:00:00.1Z hello" ;;\n'
                           '  update) echo "Looking for newer images..."; echo " a2abf6c4d29d Pull complete"; echo " Container media-web-1  Started" ;;\n'
                           '  *) echo ok ;;\nesac\n')
os.chmod(fake_sudo, 0o755)
compose.SUDO = fake_sudo
r = boss.get("/api/compose/stacks/logs?name=media&tail=1000&since=1796032800").json()
check(r["log"].startswith("web-1  | 2026") and abs(r["now"] - time.time()) < 5, f"the log route: {r}")
check(boss.get("/api/compose/stacks/logs?name=media&tail=9").status_code == 400 and boss.get("/api/compose/stacks/logs?name=../x").status_code == 400, "bad arguments")
check(ops.get("/api/compose/stacks/logs?name=media").status_code == 403 and ops.post("/api/compose/stacks/update", json={"name": "media"}).status_code == 403,
      "administrators only")
jid = boss.post("/api/compose/stacks/update", json={"name": "media"}).json()["job"]
for _ in range(50):
    j = boss.get("/api/containers/jobs/" + jid).json()
    if j["status"] != "running":
        break
    time.sleep(0.1)
check(j["status"] == "done" and j["progress"]["parts"] == 1 and j["title"] == "Update stack media", f"update as a job: {j}")
log = open(os.path.join(d, "sudo.log")).read()
check("logs media 1000 1796032800" in log and "update media" in log, f"the helper is asked: {log}")
ev = [x for x in map(json.loads, AU.AUDIT.read_text().splitlines()) if x.get("event") == "stack_update"]
check(len(ev) == 1 and ev[0]["target"] == "media" and ev[0]["ok"], f"audited: {ev}")

js = open("static/page/stacks.js").read()
html = open("static/compose.html").read()
check("innerHTML" not in js and "/api/compose/stacks/logs" in js and "/api/compose/stacks/update" in js and "/container.html?id=" in js, "the page")
check('id="slog"' in html and 'id="slogbox"' in html and 'id="slfollow"' in html, "the log section")
print("\n".join(fails) if fails else "stack logs and update ok")
sys.exit(1 if fails else 0)
