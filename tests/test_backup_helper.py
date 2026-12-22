"""Runs the real root helper against a scratch folder with a fake tar and a fake systemctl (no root files touched)."""
import json, os, re, shutil, subprocess, sys, tempfile, time
HELPER = "packaging/live/sbin/adminpanel-backup"
T = tempfile.mkdtemp(prefix="bkh"); S = T + "/state"; D = T + "/dest"; SRC = T + "/src"; os.makedirs(S); os.makedirs(SRC)
open(SRC + "/a.txt", "w").write("hello")
# fake tar: behaves like the real one, but the "slow" mode writes a few bytes and then waits (so a run can be watched and cancelled)
fake_tar = T + "/tar"
open(fake_tar, "w").write(f'''#!/bin/bash
out=""; prev=""
for a in "$@"; do if [ "$prev" = "-czf" ]; then out="$a"; fi; prev="$a"; done
if [ -f {T}/slow ]; then head -c 12345 /dev/zero > "$out"; echo $$ > {T}/tar.pid; sleep 60; fi
if [ -f {T}/fail ]; then echo "tar: boom: Cannot open" >&2; exit 2; fi
head -c 2048 /dev/zero > "$out"
''')
fake_ctl = T + "/systemctl"
open(fake_ctl, "w").write(f'''#!/bin/bash
case "$1" in
  show) if [ -f {T}/unit_active ]; then echo activating; else echo inactive; fi ;;
  stop) pkill -f "{T}/helper run" ; pkill -f "{T}/tar" ; rm -f {T}/unit_active; true ;;
  start) ;;
esac
''')
for f in (fake_tar, fake_ctl): os.chmod(f, 0o755)
src = open(HELPER).read()
for a, b in (('STATE = "/var/lib/adminpanel"', f'STATE = "{S}"'), ('LOCAL_DEST = "/var/backups/adminpanel"', f'LOCAL_DEST = "{D}"'),
             ('SYSTEMCTL = "/usr/bin/systemctl"', f'SYSTEMCTL = "{fake_ctl}"'), ('TAR = "/usr/bin/tar"', f'TAR = "{fake_tar}"'),
             ('SHARES = "/var/lib/adminpanel/shares.json"', f'SHARES = "{S}/shares.json"'), ("#!/usr/bin/python3 -I", "#!/usr/bin/python3"),
             # 7.9.80: the test machine's own free space is not what is tested here (a small VM had less than 500 MB in /tmp)
             ("MIN_FREE = 500 * 1024 * 1024", "MIN_FREE = 1024 * 1024")):
    assert a in src, a; src = src.replace(a, b)
H = T + "/helper"; open(H, "w").write(src); os.chmod(H, 0o755)
json.dump({"schedule": "daily", "hour": 3, "keep": 2, "sources": [SRC], "dest": "local"}, open(S + "/backup.json", "w"))
def run(*a, **k): return subprocess.run([sys.executable, H, *a], capture_output=True, text=True, **k)
def js(*a): r = run(*a); assert r.returncode == 0, (a, r.stderr); return json.loads(r.stdout)

# --- idle, nothing yet
st = js("status"); assert st["running"] is False and st["progress"] is None and st["last"] is None and st["archives"] == []
assert js("history") == []
assert run("cancel").returncode == 3 and "no backup is running" in run("cancel").stderr
# --- a normal run records duration, start, destination, and history
r = run("run"); assert r.returncode == 0, r.stderr
st = js("status"); L = st["last"]
assert L["ok"] is True and L["name"].endswith(".tar.gz") and L["size"] == 2048 and L["seconds"] >= 0 and L["started"] <= L["t"] and L["dest"] == "local" and L["pruned"] == 0, L
assert not os.path.exists(S + "/backup-running.json"), "the run marker must be gone after a run"
h = js("history"); assert len(h) == 1 and h[0]["ok"] and h[0]["name"] == L["name"]
# --- retention: keep=2, so the third run prunes the oldest (names have a one-second resolution)
for _ in range(2): time.sleep(1.1); assert run("run").returncode == 0
st = js("status"); assert len(st["archives"]) == 2 and js("history")[-1]["pruned"] == 1, (len(st["archives"]), js("history")[-1])
# --- a failure is recorded with its reason and does not erase the history
open(T + "/fail", "w").close(); time.sleep(1.1)
r = run("run"); assert r.returncode == 1 and "boom" in r.stderr
L = js("status")["last"]; assert L["ok"] is False and "boom" in L["error"] and L["seconds"] >= 0
h = js("history"); assert len(h) == 4 and [x["ok"] for x in h] == [True, True, True, False], h
os.remove(T + "/fail")
assert not [n for n in os.listdir(D) if n.endswith(".partial")], "a failed run removes its unfinished file"
# --- the history is bounded and survives garbage
json.dump([{"t": i, "ok": True} for i in range(100)] + ["junk", 5], open(S + "/backup-history.json", "w"))
assert len(js("history")) == 30
open(S + "/backup-history.json", "w").write("{not json"); assert js("history") == []
# --- watch a run, refuse a second one, then cancel it safely
open(T + "/slow", "w").close(); open(T + "/unit_active", "w").close()
p = subprocess.Popen([sys.executable, H, "run"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
for _ in range(50):
    if os.path.exists(T + "/tar.pid"): break
    time.sleep(0.1)
st = js("status"); assert st["running"] is True and st["progress"]["since"] and st["progress"]["partial_bytes"] == 12345, st["progress"]
assert js("brief")["running"] is True
r = run("run"); assert r.returncode == 3 and "already running" in r.stderr, "a second run must be refused"
last_before = js("status")["last"]
r = run("cancel"); assert r.returncode == 0 and "cancelled" in r.stdout, (r.stdout, r.stderr)
p.wait(timeout=20)
st = js("status"); assert st["running"] is False and st["progress"] is None
assert not [n for n in os.listdir(D) if n.endswith(".partial")], "cancel removes the unfinished file"
assert st["last"] == last_before, "cancel must not rewrite the last result (it would raise a false 'backup failed' alert)"
assert js("history")[-1]["cancelled"] is True and js("history")[-1]["ok"] is False
assert len([n for n in os.listdir(D) if n.endswith(".tar.gz")]) == 2, "finished copies are untouched"
# --- cancelling a run that systemd does not own (started in a terminal) is refused, and nothing is touched
assert not os.path.exists(T + "/unit_active")  # the fake systemctl stop removed it
if os.path.exists(T + "/tar.pid"): os.remove(T + "/tar.pid")
p = subprocess.Popen([sys.executable, H, "run"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
for _ in range(300):  # up to 30 seconds: a busy server can be slow to start it (7.9.8)
    if os.path.exists(T + "/tar.pid") and js("status")["running"]: break
    time.sleep(0.1)
r = run("cancel"); assert r.returncode == 4 and "terminal" in r.stderr, (r.returncode, r.stderr)
assert js("status")["running"] is True
p.kill(); subprocess.run(["pkill", "-f", T + "/tar"]); p.wait()
# --- a stale marker (the helper was killed) is not believed once the lock is free
open(S + "/backup-running.json", "w").write('{"since": 1}')
st = js("status"); assert st["running"] is False and st["progress"] is None
shutil.rmtree(T)
print("backup helper tests ok")
