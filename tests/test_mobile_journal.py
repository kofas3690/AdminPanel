"""7.9.46: the journal on the phone (the Logs explorer of 7.9.44): /api/mobile/v1/journal, its volume, one entry's
fields and the sources, read only, for anyone who may view; features.journal. journalctl is a stand-in that filters
canned entries by its arguments."""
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
if "-F" in a:
    for n in sorted({{e["SYSLOG_IDENTIFIER"] for e in E}}): print(n)
    sys.exit(0)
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

import journal, mobileapi
journal.JOURNALCTL = fake
def last_call():
    return json.loads(open(calls).read().splitlines()[-1])
check(mobileapi.FEATURES.get("journal") is True, "features.journal")

import pyotp
from fastapi.testclient import TestClient
from argon2 import PasswordHasher
import auth
ph = PasswordHasher(); sec = pyotp.random_base32()
auth.save_users({"eye": {"hash": ph.hash("Eye!pass1234"), "totp": sec, "role": "viewer"}})
auth.check_totp = lambda u, s, c: c.isdigit() and len(c) == 6
import paneladmin, mobile
paneladmin.check_totp = auth.check_totp
os.system(f"openssl req -x509 -newkey rsa:2048 -nodes -keyout {d}/k.pem -out {d}/c.pem -days 2 -subj /CN=test 2>/dev/null")
mobile.CERT = __import__("pathlib").Path(d + "/c.pem")
from app import app
web = TestClient(app, base_url="https://testserver", client=("203.0.113.7", 4444))
assert web.post("/api/login", json={"username": "eye", "password": "Eye!pass1234", "code": "123456"}).status_code == 200
j = web.post("/api/mobile/pair/start", json={"password": "Eye!pass1234", "code": "123456", "name": "Pixel", "read_only": True}).json()
t = TestClient(app, base_url="https://testserver", client=("198.51.100.9", 5555)).post("/api/mobile/pair", json={"code": j["code"], "device": "Pixel 8"}).json()["token"]
ph_ = TestClient(app, base_url="https://testserver", client=("198.51.100.9", 5555)); ph_.headers.update({"Authorization": "Bearer " + t})
import fixturesave
FIX = os.environ.get("FIXDIR", d + "/fix"); os.makedirs(FIX, exist_ok=True)

r = ph_.get("/api/mobile/v1/journal?range=6h&priority=7&lines=50"); fixturesave.save(FIX, "journal_list_7946", r)
b = r.json()["data"]
check(r.status_code == 200 and len(b["entries"]) == 50 and b["more"] and b["lines"] == 50, "a look-only viewer's phone: the newest 50, and more")
e = b["entries"][-1]
check(set(e) == {"t", "p", "u", "m", "c"} and e["m"] == "line 179" and e["c"] == "s=ab;i=b3" and b["cursor"] == "s=ab;i=b3", "each entry: time, priority, source, message, cursor; newest last")
check("--since=-6h" in last_call() and "-n" in last_call() and last_call()[last_call().index("-n") + 1] == "150", "journalctl: the range and the count (three times as many for a viewer, 7.9.100)")
r = ph_.get("/api/mobile/v1/journal?range=6h&lines=9999"); check(r.json()["data"]["lines"] == 500, "at most 500")
r = ph_.get(f"/api/mobile/v1/journal?start={now - 3600}&end={now - 1800}&priority=3")
b = r.json()["data"]
check(r.status_code == 200 and all(x["p"] <= 3 for x in b["entries"]) and len(b["entries"]) == 4 and not b["more"], f"a window, errors only: {len(b['entries'])}")
r = ph_.get("/api/mobile/v1/journal?range=6h&priority=7&ident=nginx&after=s%3Dab%3Bi%3Da0")
b = r.json()["data"]
check(r.status_code == 200 and "--after-cursor=s=ab;i=a0" in last_call() and "-t" in last_call() and not b["more"], "newer than a cursor, one source")
check(ph_.get("/api/mobile/v1/journal?range=30d").status_code == 422, "an unknown range: 422")
check(ph_.get(f"/api/mobile/v1/journal?start={now - 10}&end={now}").status_code == 400, "a window under a minute: 400")
check(ph_.get("/api/mobile/v1/journal?q=" + "x" * 101).status_code == 400, "a search over 100 characters: 400")
check(ph_.get("/api/mobile/v1/journal?ident=bad%20name").status_code == 400, "a bad source: 400")

r = ph_.get("/api/mobile/v1/journal/volume?range=6h&priority=7"); fixturesave.save(FIX, "journal_volume_7946", r)
v = r.json()["data"]
check(r.status_code == 200 and v["step_seconds"] == 300 and v["total"] == 180 and not v["partial"] and v["to"] - v["from"] == 21600, "the chart: 5-minute bars over 6 hours")
check(all(isinstance(x, list) and len(x) == 4 for x in v["buckets"]) and sum(x[1] for x in v["buckets"]) == 18, "bars as [t, errors, warnings, other]")
r = ph_.get(f"/api/mobile/v1/journal/volume?start={now - 1800}&end={now}&priority=7")
check(r.json()["data"]["step_seconds"] == 15 and r.json()["data"]["total"] == 30, "a window's chart")

r = ph_.get("/api/mobile/v1/journal/entry", params={"cursor": "s=ab;i=a"}); fixturesave.save(FIX, "journal_entry_7946", r)
x = r.json()["data"]
check(r.status_code == 200 and x["m"] == "line 10" and x["p"] == 3 and x["fields"]["_PID"] == "1010", "one entry's fields")
check("_CMDLINE" not in x["fields"] and "SECRETPASS" not in r.text, "never the command line")
check(ph_.get("/api/mobile/v1/journal/entry", params={"cursor": "s=ab;i=zzz"}).status_code == 404, "gone: 404")

r = ph_.get("/api/mobile/v1/journal/sources"); fixturesave.save(FIX, "journal_sources_7946", r)
check(r.status_code == 200 and r.json()["data"]["sources"] == ["nginx", "sshd"], "the sources")
print("\n" + ("ALL OK" if not fails else f"{len(fails)} FAILED"))
raise SystemExit(1 if fails else 0)
