"""Folders the administrator leaves out: checked on save, honoured by the real tar, and measured by the real du."""
import json, os, shutil, subprocess, sys, tarfile, tempfile
HELPER = "packaging/live/sbin/adminpanel-backup"
T = tempfile.mkdtemp(prefix="bkx"); S = T + "/state"; D = T + "/dest"; SRC = T + "/home"
os.makedirs(S)
files = {"kofi/notes.txt": "keep" * 10, "kofi/proj/main.py": "keep", "kofi/Downloads/big.iso": "x" * 200000, "kofi/Downloads/sub/more.bin": "y" * 1000,
         "kofi/videos/clip.mp4": "z" * 50000, "kofi/.cache/pip/y": "c" * 90000, "kofi/proj2/keep.txt": "keep",
         "other/.vscode-server/bin/node": "v" * 80000}
for rel, body in files.items():
    os.makedirs(os.path.dirname(f"{SRC}/{rel}"), exist_ok=True); open(f"{SRC}/{rel}", "w").write(body)
fake_ctl = T + "/systemctl"; open(fake_ctl, "w").write("#!/bin/bash\ncase \"$1\" in show) echo inactive;; esac\n"); os.chmod(fake_ctl, 0o755)
src = open(HELPER).read()
for a, b in (('STATE = "/var/lib/adminpanel"', f'STATE = "{S}"'), ('LOCAL_DEST = "/var/backups/adminpanel"', f'LOCAL_DEST = "{D}"'),
             ('SYSTEMCTL = "/usr/bin/systemctl"', f'SYSTEMCTL = "{fake_ctl}"'),
             ('SHARES = "/var/lib/adminpanel/shares.json"', f'SHARES = "{S}/shares.json"'), ("#!/usr/bin/python3 -I", "#!/usr/bin/python3"),
             # 7.9.80: the test machine's own free space is not what is tested here (a small VM had less than 500 MB in /tmp)
             ("MIN_FREE = 500 * 1024 * 1024", "MIN_FREE = 1024 * 1024")):
    assert a in src, a; src = src.replace(a, b)
H = T + "/helper"; open(H, "w").write(src); os.chmod(H, 0o755)
def run(*args, stdin=None):
    return subprocess.run([sys.executable, H, *args], input=stdin, capture_output=True, text=True)
def settings(exclude, sources=None, **kw):
    return json.dumps({"schedule": "off", "hour": 3, "keep": 3, "sources": sources or [SRC], "dest": "local", "exclude": exclude, **kw})
# --- refused on save
for bad, why in (([SRC + "/kofi/Down*"], "invalid folder"), ([SRC + "/kofi/[a]"], "invalid folder"), (["kofi/Downloads"], "full path"), ([SRC + "/kofi/../kofi/Downloads"], "full path"),
                 ([SRC + "/kofi/Downloads/"], "full path"), ([SRC], "not inside"), ([T + "/state"], "not inside"), ([SRC + "/kofi/nope"], "does not exist"),
                 ([SRC + "/a\nb"], "invalid"), ("x", "at most"), ([SRC + "/kofi/x%d" % i for i in range(31)], "at most"), ([5], "invalid")):
    r = run("set", stdin=settings(bad)); assert r.returncode != 0, (bad, r.stdout); assert why in (r.stderr + r.stdout), (bad, r.stderr)
assert not os.path.exists(S + "/backup.json"), "a refused save must change nothing"
r = run("set", stdin=json.dumps({"schedule": "off", "hour": 3, "keep": 3, "sources": [SRC], "dest": "local"})); assert r.returncode != 0   # the old five-key form is no longer valid
# --- saved, deduplicated, and shown in status
ex = [SRC + "/kofi/Downloads", SRC + "/kofi/videos", SRC + "/kofi/Downloads"]
r = run("set", stdin=settings(ex)); assert r.returncode == 0, r.stderr
assert json.load(open(S + "/backup.json"))["exclude"] == [SRC + "/kofi/Downloads", SRC + "/kofi/videos"]
assert json.loads(run("status").stdout)["config"]["exclude"] == [SRC + "/kofi/Downloads", SRC + "/kofi/videos"]
# --- the real tar leaves exactly those out (and not a folder that merely starts with the same letters)
r = run("run"); assert r.returncode == 0, (r.stdout, r.stderr)
arc = [n for n in os.listdir(D) if n.endswith(".tar.gz")]; assert len(arc) == 1
names = tarfile.open(D + "/" + arc[0]).getnames()
for keep in ("kofi/notes.txt", "kofi/proj/main.py", "kofi/proj2/keep.txt"):
    assert any(n.endswith(keep) for n in names), keep
for gone in ("Downloads", "big.iso", "more.bin", "videos", "clip.mp4", ".cache", ".vscode-server"):
    assert not any(gone in n for n in names), (gone, [n for n in names if gone in n])
# --- an older config without the key still works
c = json.load(open(S + "/backup.json")); del c["exclude"]; json.dump(c, open(S + "/backup.json", "w"))
assert json.loads(run("status").stdout)["config"]["exclude"] == []
# --- measuring
run("set", stdin=settings([SRC + "/kofi/Downloads"]))
r = run("sizes"); assert r.returncode == 0, r.stderr
j = json.loads(r.stdout); by = {f["path"]: f for f in j["folders"]}
assert j["total"] >= 380000 and set(j["totals"]) == {SRC}
assert by[SRC + "/kofi/Downloads"]["skipped"] is True and by[SRC + "/kofi/videos"]["skipped"] is False
assert by[SRC + "/kofi/.cache"]["skipped"] is True and by[SRC + "/other/.vscode-server"]["skipped"] is True        # the standard tool folders count as left out
assert j["folders"][0]["bytes"] >= j["folders"][-1]["bytes"]
# left out = Downloads + .cache + .vscode-server (each counted once)
dsk = lambda p: by[p]["bytes"]
assert j["left_out_bytes"] == dsk(SRC + "/kofi/Downloads") + dsk(SRC + "/kofi/.cache") + dsk(SRC + "/other/.vscode-server"), j["left_out_bytes"]
shutil.rmtree(T)
print("backup exclude ok")
