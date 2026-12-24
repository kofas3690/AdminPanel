"""7.9.44: the Logs explorer. The Journal page gains a chart of how many entries match over time (errors, warnings and
the rest stacked), drag or click on it to look at just that stretch, an entry opens to show its fields (a chosen few),
a click on its source shows only that source, and the Dashboard's "Logs for this time" opens the journal for the
time its graphs show. journalctl is replaced by a stand-in that filters canned entries by its arguments."""
import json, os, sys, tempfile, time
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, os.getcwd())
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)

now = int(time.time())
# 3 hours of entries, one a minute; every 10th an error, every 7th a warning; one with fields that must not show
E = []
for i in range(180):
    t = now - (180 - i) * 60
    p = 3 if i % 10 == 0 else 4 if i % 7 == 0 else 6
    E.append({"__CURSOR": f"s=ab;i={i:x}", "__REALTIME_TIMESTAMP": str(t * 1_000_000 + 5), "PRIORITY": str(p),
              "SYSLOG_IDENTIFIER": "nginx" if i % 2 else "sshd", "_SYSTEMD_UNIT": "nginx.service" if i % 2 else "ssh.service",
              "_PID": str(1000 + i), "_BOOT_ID": "b1", "MESSAGE": f"line {i}", "_CMDLINE": "mysql -pSECRETPASS",
              "_HOSTNAME": "testserver1"})
data = os.path.join(d, "entries.json"); json.dump(E, open(data, "w"))
calls = os.path.join(d, "calls")
fake = os.path.join(d, "journalctl")
open(fake, "w").write(f"""#!{sys.executable}
import json, sys
open({calls!r}, "a").write(json.dumps(sys.argv[1:]) + "\\n")
E = json.load(open({data!r}))
a = sys.argv[1:]
n = None; since = until = None; pr = 7; ident = None; cursor = None; fields = None
for i, x in enumerate(a):
    if x == "-n": n = int(a[i + 1])
    if x == "-p": pr = int(a[i + 1])
    if x == "-t": ident = a[i + 1]
    if x.startswith("--since=@"): since = int(x[9:])
    if x.startswith("--since=-1h"): since = {now} - 3600
    if x.startswith("--until=@"): until = int(x[9:])
    if x.startswith("--cursor="): cursor = x[9:]
    if x.startswith("--output-fields="): fields = x[16:].split(",")
out = []
for e in E:
    t = int(e["__REALTIME_TIMESTAMP"]) // 1000000
    if since is not None and t < since: continue
    if until is not None and t > until: continue
    if int(e["PRIORITY"]) > pr: continue
    if ident and e["SYSLOG_IDENTIFIER"] != ident: continue
    out.append(e)
if cursor:
    out = [e for e in out if e["__CURSOR"] >= cursor and E.index(e) >= [x["__CURSOR"] for x in E].index(cursor)] if cursor in [x["__CURSOR"] for x in E] else []
if n: out = out[-n:]
for e in out:
    if fields: e = {{k: v for k, v in e.items() if k in fields or k.startswith("__")}}
    print(json.dumps(e))
""")
os.chmod(fake, 0o755)

import journal
from fastapi import HTTPException
journal.JOURNALCTL = fake
def last_call():
    return json.loads(open(calls).read().splitlines()[-1])

# windows
check(journal.window("24h", None, None, now=now) == (["--since=-24h"], (now - 86400, now)), "a named range, and its ends")
check(journal.window("boot", None, None, now=now) == (["--boot"], None), "the current boot: ends not known before")
check(journal.window("", now - 600, now, now=now) == ([f"--since=@{now - 600}", f"--until=@{now}"], (now - 600, now)), "a window")
check(journal.window("", now - 600, now + 9999, now=now)[1][1] == now + 60, "the end is not in the future")
for bad in (("2y", None, None), ("", now - 30, now), ("", now - 600, None), ("", 0, 100), ("", now, now - 600)):
    try:
        journal.window(*bad, now=now); check(False, f"refused {bad}")
    except HTTPException as e:
        check(e.status_code == 400, f"refused: {e.detail}")
check([journal.nice_step(s) for s in (3600, 21600, 86400, 604800, 600)] == [30, 300, 900, 7200, 5], "about 120 bars, in round steps")

from fastapi.testclient import TestClient
from argon2 import PasswordHasher
import auth
ph = PasswordHasher()
auth.save_users({"eye": {"hash": ph.hash("Eye!pass1234"), "totp": "x", "role": "viewer"}})
auth.check_totp = lambda u, s, c: c.isdigit() and len(c) == 6
from app import app
eye = TestClient(app, base_url="https://testserver", client=("203.0.113.9", 4444))
assert eye.post("/api/login", json={"username": "eye", "password": "Eye!pass1234", "code": "123456"}).status_code == 200

# the list, in a window
r = eye.get(f"/api/journal?start={now - 3600}&end={now - 1800}&priority=7&lines=500"); j = r.json()
check(r.status_code == 200 and all(now - 3600 <= e["t"] // 1000 <= now - 1800 for e in j["entries"]) and len(j["entries"]) == 31,
      f"the list in a window: {len(j.get('entries', []))} entries")
check(f"--since=@{now - 3600}" in last_call() and f"--until=@{now - 1800}" in last_call(), "journalctl got the window")
check(all(e["c"].startswith("s=ab;i=") for e in j["entries"]), "each entry has its cursor")
check(eye.get(f"/api/journal?start={now - 10}&end={now}").status_code == 400, "a window under a minute: 400")
check(eye.get("/api/journal?rng=24h&lines=200").status_code == 200 and "--since=-24h" in last_call(), "the old call still works")

# the chart
r = eye.get("/api/journal/volume?rng=6h&priority=7"); v = r.json()
check(r.status_code == 200 and v["step"] == 300 and v["end"] - v["start"] == 21600 and v["total"] == 180 and not v["partial"], f"6 hours: {v.get('step')} s bars, {v.get('total')} entries")
check(sum(b["err"] for b in v["buckets"]) == 18 and sum(b["warn"] for b in v["buckets"]) == sum(1 for i in range(180) if i % 10 and i % 7 == 0)
      and sum(b["err"] + b["warn"] + b["other"] for b in v["buckets"]) == 180, "errors, warnings and the rest counted")
check("--output-fields=PRIORITY,SYSLOG_IDENTIFIER,_SYSTEMD_UNIT" in last_call(), "it reads only the time and priority (and for a viewer the source, to leave out the panel's own lines, 7.9.100)")
r = eye.get("/api/journal/volume?rng=6h&priority=3"); v = r.json()
check(v["total"] == 18 and sum(b["other"] + b["warn"] for b in v["buckets"]) == 0, "the filters count too (errors only)")
r = eye.get("/api/journal/volume?rng=6h&priority=7&ident=nginx")
check(r.json()["total"] == 90 and "-t" in last_call(), "and the source")
r = eye.get(f"/api/journal/volume?start={now - 1800}&end={now}&priority=7"); v = r.json()
check(v["step"] == 15 and v["total"] == 30 and v["start"] == now - 1800, f"a zoomed window: {v['step']} s bars")
r = eye.get("/api/journal/volume?rng=boot&priority=7"); v = r.json()
check(r.status_code == 200 and v["start"] == now - 180 * 60 and v["end"] == now - 60 and v["total"] == 180, "the boot: from the first entry to the last")
journal.VOLUME_MAX = 50
v = eye.get("/api/journal/volume?rng=6h&priority=7").json()
check(v["partial"] and v["total"] == 50, "a cap: it stops, and says so")
journal.VOLUME_MAX = 500_000

# one entry
r = eye.get("/api/journal/entry", params={"cursor": "s=ab;i=a"}); e = r.json()
check(r.status_code == 200 and e["m"] == "line 10" and e["p"] == 3 and e["fields"]["_PID"] == "1010" and e["fields"]["_HOSTNAME"] == "testserver1", "an entry's fields")
check("_CMDLINE" not in e["fields"] and "SECRETPASS" not in r.text, "only the chosen fields: no command line")
check(eye.get("/api/journal/entry", params={"cursor": "s=ab;i=zzz"}).status_code == 404, "gone from the journal: 404")
check(eye.get("/api/journal/entry", params={"cursor": "x y"}).status_code == 400, "a bad cursor: 400")

# the pages
js = open("static/page/logs.js").read(); html = open("static/logs.html").read()
check('"/api/journal/volume?"' in js and '"/api/journal/entry?"' in js and "function setWin" in js and "function onlySource" in js and "function around" in js,
      "the page: the chart, the details, the zoom, the source filter, around this time")
check('id="volc"' in html and 'id="zoomed"' in html, "the chart and the zoomed bar")
check('id="tologs"' in open("static/dashboard.html").read() and '"/logs.html?"' in open("static/page/dashboard.js").read(), "the Dashboard: Logs for this time")
print("\n" + ("ALL OK" if not fails else f"{len(fails)} FAILED"))
raise SystemExit(1 if fails else 0)
