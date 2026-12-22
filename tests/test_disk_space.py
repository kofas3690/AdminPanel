"""7.9.81: disk space warnings and safe clean-ups.
  - the helper's three new clean-ups (unpacked update kits, crash reports, old snap versions), in a sandbox, and that
    symbolic links are never followed
  - the new warnings: too little room on a big disk whatever the percentage, and "/ is filling up: full in about N"
  - the phone's ideas and its one-tap clean for the safe ones (administrators on a full phone)"""
import json, os, shutil, subprocess, sys, tempfile, time
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, os.getcwd())
from pathlib import Path
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)

# ---------------------------------------------------------------- the helper
H = {"__name__": "helper"}
exec(compile(Path("packaging/live/sbin/adminpanel-freespace").read_text(), "adminpanel-freespace", "exec"), H)
SB = Path(tempfile.mkdtemp())
homes, root, crash, snaps, outside = SB / "home", SB / "root", SB / "crash", SB / "snaps", SB / "outside"
for p in (homes, root, crash, snaps, outside):
    p.mkdir()
def mk(p, size=4096):
    p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(b"x" * size)
mk(homes / "kofas/.cache/adminpanel-kits/7.9.79-fc0f2b65a066/adminpanel-7.9.79-only/apply.sh", 200_000)
mk(homes / "kofas/.cache/adminpanel-kits/7.9.80-1f25c356baae/kit.patch", 100_000)
mk(root / ".cache/adminpanel-kits/7.9.70-aaaa/x", 50_000)
mk(homes / "kofas/.cache/other-app/keep.me")
mk(outside / "precious.txt")
(homes / "kofas/.cache/adminpanel-kits/link-out").symlink_to(outside)                 # a link inside: removed as a link
mk(SB / "eve-home/.cache/adminpanel-kits/should-stay.txt")
(homes / "eve").symlink_to(SB / "eve-home")                                            # a person's folder that is a link: left alone
mk(SB / "mal/.cache/adminpanel-kits/also-stays.txt")
(homes / "mal").mkdir(); (homes / "mal/.cache").symlink_to(SB / "mal/.cache")           # a .cache that is a link: left alone
mk(crash / "_usr_bin_foo.1000.crash", 30_000); mk(crash / "_usr_bin_foo.1000.upload", 10); mk(crash / "notes.txt")
(crash / "link.crash").symlink_to(outside / "precious.txt")
mk(snaps / "core22_1380.snap", 70_000)
H.update(HOMES=str(homes), ROOT_HOME=str(root), CRASH_DIR=str(crash), SNAPS_DIR=str(snaps), SNAP=str(SB / "snap"))
SNAP_OUT = """Name    Version   Rev    Tracking       Publisher   Notes
core22  20240111  1380   latest/stable  canonical**  base,disabled
core22  20240408  1564   latest/stable  canonical**  base
lxd     5.21.1    28460  5.21/stable    canonical**  disabled
lxd     5.21.2    29351  5.21/stable    canonical**  -
"""
CALLS, FREE = [], [10_000]
class R:
    def __init__(s, out="", code=0, err=""): s.stdout, s.returncode, s.stderr = out, code, err
def fake_run(argv, timeout=60):
    CALLS.append(argv)
    if argv[1:] == ["list", "--all"]:
        return R(SNAP_OUT)
    if argv[1] == "remove":
        FREE[0] += 1000
        return R("", 0 if "lxd" not in argv[2] else 1, "error: cannot remove")
    raise AssertionError(argv)
H["run"] = fake_run; H["free_now"] = lambda: FREE[0]; H["settled_free"] = lambda: FREE[0]
OUT = []
H["print"] = lambda *a, **k: OUT.append(a[0])
Path(H["SNAP"]).write_text("")                                                         # "snapd is installed"

dirs = H["kit_dirs"]()
check(sorted(dirs) == sorted([str(root / ".cache/adminpanel-kits"), str(homes / "kofas/.cache/adminpanel-kits")]),
      f"kit folders: root's and each real person folder's, never through a link: {dirs}")
kb = sum(H["folder_bytes"](x) for x in dirs)
check(kb >= 350_000, f"their size counts the files, not what a link points to: {kb}")
cf = sorted(os.path.basename(x) for x in H["crash_files"]())
check(cf == ["_usr_bin_foo.1000.crash", "_usr_bin_foo.1000.upload"], f"crash reports: only .crash/.upload files, never a link: {cf}")
old = H["old_snaps"]()
check(old == [{"name": "core22", "rev": "1380", "bytes": (snaps / "core22_1380.snap").stat().st_blocks * 512},
              {"name": "lxd", "rev": "28460", "bytes": 0}], f"old snaps: the disabled revisions only: {old}")
H["cmd_kits_clean"]()
j = json.loads(OUT[-1])
check(j["result"] == "Removed 4 unpacked update kits." and not any((homes / "kofas/.cache/adminpanel-kits").iterdir())
      and not any((root / ".cache/adminpanel-kits").iterdir()), f"kits-clean empties the kit folders: {j}")
check((homes / "kofas/.cache/adminpanel-kits").is_dir(), "the folders themselves stay")
check((outside / "precious.txt").exists(), "a link inside was removed as a link: what it pointed to is untouched")
check((SB / "eve-home/.cache/adminpanel-kits/should-stay.txt").exists() and (SB / "mal/.cache/adminpanel-kits/also-stays.txt").exists(),
      "folders reached through links are left alone")
check((homes / "kofas/.cache/other-app/keep.me").exists(), "other caches are not touched")
H["cmd_kits_clean"]()
check(json.loads(OUT[-1])["result"] == "No unpacked update kits.", "a second time: nothing to do, said so")
H["cmd_crash_clean"]()
check(json.loads(OUT[-1])["result"] == "Deleted 2 crash reports." and (crash / "notes.txt").exists() and (crash / "link.crash").is_symlink()
      and (outside / "precious.txt").exists(), "crash-clean deletes the reports only")
CALLS.clear()
H["cmd_snap_old"]()
j = json.loads(OUT[-1])
check([c[1:] for c in CALLS if c[1] == "remove"] == [["remove", "core22", "--revision=1380"], ["remove", "lxd", "--revision=28460"]],
      f"snap-old removes exactly the disabled revisions: {CALLS}")
check(j["removed"] == ["core22 1380"] and "Could not remove: lxd 28460" in j["result"] and j["freed_bytes"] == 2000, f"and says what it could not: {j}")
Path(H["SNAP"]).unlink()
check(H["old_snaps"]() == [], "no snapd: nothing")
src = Path("packaging/live/sbin/adminpanel-freespace").read_text()
check('if a == ["kits-clean"]' in src and 'if a == ["crash-clean"]' in src and 'if a == ["snap-old"]' in src, "the helper takes the three new words, and nothing else")
sud = Path("packaging/files/usr/share/adminpanel/sudoers/adminpanel-freespace").read_text()
check(all(f"adminpanel-freespace {w}" in sud for w in ("kits-clean", "crash-clean", "snap-old")) and "*" not in sud, "the sudo rule: exactly these, no wildcards")

# ---------------------------------------------------------------- the warnings
import alerts as AL, fsusage
GB, MB = 1024 ** 3, 1024 ** 2
DISKS = {}
fsusage.mounts = lambda network=False: [{"device": dev, "mount": mnt, "fstype": "ext4", "readonly": False, "network": False} for mnt, (dev, _t, _f) in DISKS.items()]
fsusage.stat = lambda path, timeout=2: ("ok", {"total": DISKS[path][1], "free": DISKS[path][2], "percent": (DISKS[path][1] - DISKS[path][2]) / DISKS[path][1] * 100,
                                               "inodes_total": 0, "inodes_free": 0})
cfg = {"disk_warn": 85, "disk_crit": 95}
DISKS.update({"/": ("/dev/sda1", 20 * GB, 4 * GB), "/boot": ("/dev/sda2", 1 * GB, 300 * MB)})
check(AL.disk_alerts(cfg) == [], "a disk with room: nothing; a small /boot at 70% with 300 MB free: nothing (it is under 8 GB)")
cfg2 = {"disk_warn": 97, "disk_crit": 99}                                     # an administrator who raised the limits
DISKS["/"] = ("/dev/sda1", 20 * 10 ** 9, 900 * 10 ** 6)
a = AL.disk_alerts(cfg2)
check(len(a) == 1 and a[0]["severity"] == "warning" and a[0]["title"] == "/ has only 900 MB free"
      and a[0]["link"] == "/freespace.html" and "Free up space" in a[0]["detail"], f"under 1 GB free on a 20 GB disk: a warning whatever the percentage: {a}")
DISKS["/"] = ("/dev/sda1", 20 * GB, 400 * MB)
a = AL.disk_alerts(cfg2)
check(a[0]["severity"] == "critical" and "Backups and updates stop below 500 MB" in a[0]["detail"], f"under 500 MB: critical, and why: {a}")
DISKS["/"] = ("/dev/sda1", 20 * GB, 400 * MB)
a = AL.disk_alerts(cfg)
check(len(a) == 1 and a[0]["title"].startswith("/ is 98% full") and a[0]["severity"] == "critical", f"one alert per disk, the percentage title when both apply: {a}")
DISKS.clear()

now = 1_800_000_000
def pts(start_pct, end_pct, hours=24, n=48):
    return [(now - hours * 3600 + i * hours * 3600 // (n - 1), start_pct + (end_pct - start_pct) * i / (n - 1)) for i in range(n)]
check(AL.fill_rate(pts(60, 60)) is None, "flat: nothing")
check(AL.fill_rate(pts(60, 61)) is None, "a rise under 2 points a day: nothing")
check(AL.fill_rate(pts(70, 60)) is None, "shrinking: nothing")
check(AL.fill_rate(pts(60, 80, hours=6, n=20)) is None, "under 12 hours of samples: no judgement yet")
check(AL.fill_rate(pts(60, 70)[:5]) is None, "too few samples: nothing")
pct, slope = AL.fill_rate(pts(70, 90))
check(abs(pct - 90) < 0.01 and abs(slope * 86400 - 20) < 0.5, f"20 points a day: {pct} {slope * 86400}")
check(AL.words_for(7200) == "2 hours" and AL.words_for(3600) == "1 hour" and AL.words_for(3 * 86400) == "3 days", "the time in words")
import metrics
def series(points):
    return lambda start, end: (60, [{"t": t, "disk": d} for t, d in points])
class DU:
    total = 100 * 10 ** 9
AL.psutil.disk_usage = lambda p: DU
metrics.series_between = series(pts(70, 90))
a = AL.fill_alerts(cfg, now)
check(a and a[0]["title"].startswith("/ is filling up: full in about") and "growing by about 20.0 GB a day" in a[0]["detail"] and a[0]["link"] == "/usage.html", f"filling up: {a}")
check(a[0]["severity"] == "warning", f"half a day left (90% at 20 points a day): {a[0]['title']} {a[0]['severity']}")
metrics.series_between = series(pts(80, 96))
a = AL.fill_alerts(cfg, now)
check(a and a[0]["severity"] == "critical", f"under 12 hours left: critical: {a}")
metrics.series_between = series(pts(20, 23))
check(AL.fill_alerts(cfg, now) == [], "growing, but full only in weeks: nothing")
check("fill_alerts(cfg)" in Path("alerts.py").read_text(), "it is part of the alert scan")

# ---------------------------------------------------------------- the phone
import mobilefreespace as MF, freespace as FS
STATUS = {"total": 20 * GB, "free": 2 * GB, "apt_cache_bytes": 300 * MB, "journal_bytes": 50 * MB, "removable": [], "removable_error": None,
          "lvm": None, "kits_bytes": 500 * MB, "crash_bytes": 0, "crash_count": 0, "old_snaps": [{"name": "core22", "rev": "1380", "bytes": 70 * MB}]}
ideas = {i["id"]: i for i in MF.shape(STATUS)["ideas"]}
check(ideas["kits"]["cleanable"] and ideas["apt_cache"]["cleanable"] and ideas["kits"]["bytes"] == 500 * MB, "kits and the package cache: cleanable from the phone")
check("crash" not in ideas, "no crash reports: not listed")
ideas0 = [i["id"] for i in MF.shape({**STATUS, "kits_bytes": 0, "old_snaps": []})["ideas"]]
check(set(ideas0) == {"apt_cache", "unused_packages", "journal", "grow_root"}, f"none of the new ones: the four from before, as older apps know them: {ideas0}")
check(ideas["old_snaps"]["available"] and not ideas["old_snaps"]["cleanable"], "old snaps: shown, but cleaned on the web")
check(not ideas["unused_packages"]["cleanable"] and not ideas["grow_root"]["cleanable"], "packages and the volume: web only")
import pyotp, auth, paneladmin, mobile, audit as A
from argon2 import PasswordHasher
from fastapi.testclient import TestClient
ph = PasswordHasher(); sec = pyotp.random_base32()
auth.save_users({"boss": {"hash": ph.hash("Boss!pass123"), "totp": sec}, "ops": {"hash": ph.hash("Ops!pass1234"), "totp": sec, "role": "operator"}})
auth.check_totp = lambda u, s, c: c == "123456"; paneladmin.check_totp = auth.check_totp
os.system(f"openssl req -x509 -newkey rsa:2048 -nodes -keyout {d}/k.pem -out {d}/c.pem -days 2 -subj /CN=test 2>/dev/null")
mobile.CERT = Path(d + "/c.pem")
from app import app
def phone(u, p, ro=False):
    w = TestClient(app, base_url="https://testserver", client=("203.0.113.7", 4444))
    assert w.post("/api/login", json={"username": u, "password": p, "code": "123456"}).status_code == 200
    j = w.post("/api/mobile/pair/start", json={"password": p, "code": "123456", "name": "P", "read_only": ro}).json()
    t = TestClient(app, base_url="https://testserver", client=("198.51.100.9", 5555)).post("/api/mobile/pair", json={"code": j["code"], "device": "Pixel"}).json()["token"]
    c = TestClient(app, base_url="https://testserver", client=("198.51.100.9", 5555)); c.headers.update({"Authorization": "Bearer " + t}); return c
pb, pro, po = phone("boss", "Boss!pass123"), phone("boss", "Boss!pass123", ro=True), phone("ops", "Ops!pass1234")
RAN = []
def fake_helper(*args, timeout=120):
    RAN.append(args)
    if args == ("status",):
        return STATUS
    return {"result": "Removed 2 unpacked update kits.", "freed_bytes": 500 * MB, "free": 2.5 * GB}
FS.run = fake_helper
caps = lambda c: c.get("/api/mobile/v1/capabilities").json()["data"]
check(caps(pb)["capabilities"]["freespace_clean"] and not caps(pro)["capabilities"]["freespace_clean"] and not caps(po)["capabilities"]["freespace_clean"]
      and caps(po)["features"]["freespace_clean"], "cleaning from the phone: administrators on a full phone")
import fixturesave
gr = pb.get("/api/mobile/v1/freespace")
if os.environ.get("FIXDIR"):
    fixturesave.save(os.environ["FIXDIR"], "freespace_781", gr)
g = gr.json()["data"]
check({i["id"]: i["cleanable"] for i in g["ideas"]}.get("kits") is True, "the ideas say what is cleanable")
C = "/api/mobile/v1/freespace/clean"
K = [0]
def key():
    K[0] += 1; return {"Idempotency-Key": f"fsclean-{K[0]:05d}-x"}
check(po.post(C, json={"what": "kits"}, headers=key()).status_code == 403 and pro.post(C, json={"what": "kits"}, headers=key()).status_code == 403, "an operator, or a look-only phone: 403")
check(pb.post(C, json={"what": "old_snaps"}, headers=key()).status_code == 422 and pb.post(C, json={"what": "autoremove"}, headers=key()).status_code == 422,
      "only the safe ones can be asked for")
check(pb.post(C, json={"what": "kits"}).status_code == 400, "an Idempotency-Key is needed")
RAN.clear(); h = key()
r = pb.post(C, json={"what": "kits"}, headers=h)
if os.environ.get("FIXDIR"):
    fixturesave.save(os.environ["FIXDIR"], "freespace_clean_781", r)
check(r.status_code == 200 and r.json()["data"]["freed_bytes"] == 500 * MB and RAN == [("kits-clean",)], f"clean the kits: {r.text[:200]}")
check(pb.post(C, json={"what": "kits"}, headers=h).headers.get("Idempotent-Replay") == "true" and len(RAN) == 1, "the same key replays, runs nothing")
FS._busy.acquire()
check(pb.post(C, json={"what": "crash"}, headers=key()).status_code == 409, "while another cleanup runs (also one from the web): 409")
FS._busy.release()
rows = [x for x in map(json.loads, A.AUDIT.read_text().splitlines()) if x.get("event") == "freespace_kits_clean"]
check(len(rows) == 1 and rows[0]["ok"] and rows[0]["phone"] and rows[0]["freed"] == 500 * MB, f"the audit log: {rows}")

# ---------------------------------------------------------------- the web page
fj = Path("static/page/freespace.js").read_text(); fh = Path("static/freespace.html").read_text()
check(all(x in fh for x in ('id="do_kits"', 'id="do_crash"', 'id="do_snaps"')) and all(x in fj for x in ('"kits-clean"', '"crash-clean"', '"snap-old"')),
      "the Free up space page has the three new clean-ups")
shutil.rmtree(SB, ignore_errors=True)

if fails:
    print(f"{len(fails)} failed"); sys.exit(1)
print("all passed")
