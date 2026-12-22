"""The real tar, run by the real helper: editor servers and caches stay out of the archive, your files stay in."""
import json, os, shutil, subprocess, sys, tarfile, tempfile
HELPER = "packaging/live/sbin/adminpanel-backup"
T = tempfile.mkdtemp(prefix="bks"); S = T + "/state"; D = T + "/dest"; SRC = T + "/home"
os.makedirs(S)
files = {"kofi/notes.txt": "keep", "kofi/proj/main.py": "keep", "kofi/.ssh/config": "keep",
         "kofi/.vscode-server/bin/node": "big", "kofi/.cursor-server/x": "big", "kofi/.cache/pip/y": "cache",
         "other/.vscode-server-insiders/z": "big"}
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
json.dump({"schedule": "off", "hour": 3, "keep": 2, "sources": [SRC], "dest": "local"}, open(S + "/backup.json", "w"))
r = subprocess.run([sys.executable, H, "run"], capture_output=True, text=True)
assert r.returncode == 0, (r.returncode, r.stdout, r.stderr)
arc = [n for n in os.listdir(D) if n.endswith(".tar.gz")]; assert len(arc) == 1, arc
names = tarfile.open(D + "/" + arc[0]).getnames()
for keep in ("kofi/notes.txt", "kofi/proj/main.py", "kofi/.ssh/config"):
    assert any(n.endswith(keep) for n in names), keep
for gone in (".vscode-server", ".cursor-server", ".cache", ".vscode-server-insiders"):
    assert not any(gone in n for n in names), (gone, names)
shutil.rmtree(T)
print("backup skip ok")
