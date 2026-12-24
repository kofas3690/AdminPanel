"""7.9.100: the panel's own lines in the journal are for administrators. Its audit copy (adminpanel-audit) and its own
service's lines (adminpanel.service, the web server's, with each request's address) say who signed in to the panel and
from where. A viewer and an operator see every other entry on the Logs page and on the phone, but not those: not in
the list, the count chart, an opened entry, the source list, or the panel service's log on the Services page.
journalctl is replaced by a stand-in with canned entries."""
import json, os, sys, tempfile, time
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, os.getcwd())
import pyotp
from argon2 import PasswordHasher
from fastapi.testclient import TestClient
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)

IP = "198.51.100.77"
now = int(time.time())
E = []
for i in range(40):
    kind = i % 4
    e = {"__CURSOR": f"s=ab;i={i:x}", "__REALTIME_TIMESTAMP": str((now - (40 - i) * 30) * 1_000_000), "PRIORITY": "6",
         "_BOOT_ID": "b1", "_HOSTNAME": "testserver1"}
    if kind == 0:
        e.update(SYSLOG_IDENTIFIER="adminpanel-audit", SYSLOG_FACILITY="4",
                 MESSAGE=json.dumps({"user": "boss", "ip": IP, "event": "login_ok"}))
    elif kind == 1:
        e.update(SYSLOG_IDENTIFIER="uvicorn", _SYSTEMD_UNIT="adminpanel.service",
                 MESSAGE=f'INFO:     {IP}:0 - "GET /api/summary HTTP/1.1" 200 OK')
    elif kind == 2:
        e.update(SYSLOG_IDENTIFIER="sudo", _SYSTEMD_UNIT="adminpanel.service", MESSAGE=f"run {i} {IP}")
    else:
        e.update(SYSLOG_IDENTIFIER="nginx", _SYSTEMD_UNIT="nginx.service", MESSAGE=f"nginx line {i}")
    E.append(e)
data = os.path.join(d, "entries.json"); json.dump(E, open(data, "w"))
fake = os.path.join(d, "journalctl")
open(fake, "w").write(f"""#!{sys.executable}
import json, sys
E = json.load(open({data!r}))
a = sys.argv[1:]
if "-F" in a:
    print("\\n".join(sorted({{e["SYSLOG_IDENTIFIER"] for e in E}}))); sys.exit(0)
n = None; cursor = None; unit = None
for i, x in enumerate(a):
    if x == "-n": n = int(a[i + 1])
    if x == "-u": unit = a[i + 1]
    if x.startswith("--cursor="): cursor = x[9:]
out = [e for e in E if unit is None or e.get("_SYSTEMD_UNIT") == unit]
if cursor:
    out = [e for e in out if e["__CURSOR"] == cursor]
if n: out = out[-n:]
if "short-iso" in a:
    print("\\n".join(e["MESSAGE"] for e in out)); sys.exit(0)
for e in out:
    print(json.dumps(e))
""")
os.chmod(fake, 0o755)

import auth
ph = PasswordHasher()
auth.save_users({"boss": {"hash": ph.hash("Boss!pass123"), "totp": pyotp.random_base32()},
                 "viv": {"hash": ph.hash("Viv!pass1234"), "totp": pyotp.random_base32(), "role": "viewer"},
                 "ops": {"hash": ph.hash("Ops!pass1234"), "totp": pyotp.random_base32(), "role": "operator"}})
auth.check_totp = lambda u, s, c: c == "123456"
import journal, units, signin_hooks
journal.JOURNALCTL = fake
units.JOURNALCTL = fake
signin_hooks._background = lambda s, t: None
from app import app

def login(u, p):
    c = TestClient(app, base_url="https://testserver", client=("203.0.113.7", 4444))
    check(c.post("/api/login", json={"username": u, "password": p, "code": "123456"}).status_code == 200, f"{u} signed in")
    return c
boss, viv, ops = login("boss", "Boss!pass123"), login("viv", "Viv!pass1234"), login("ops", "Ops!pass1234")

# the functions themselves
check(journal.panel_own(E[0]) and journal.panel_own(E[1]) and journal.panel_own(E[2]) and not journal.panel_own(E[3]),
      "the audit copy and the panel service's lines are the panel's own; nginx's are not")
check(journal.sees_all("boss") and not journal.sees_all("viv") and not journal.sees_all("ops") and not journal.sees_all(None),
      "only an administrator sees everything")

# the web Logs page
r = boss.get("/api/journal?rng=all&lines=100").json()
check(len(r["entries"]) == 40 and IP in json.dumps(r), "an administrator sees every entry, the panel's own too")
for who, c in (("viewer", viv), ("operator", ops)):
    r = c.get("/api/journal?rng=all&lines=100")
    j = r.json()
    check(r.status_code == 200 and len(j["entries"]) == 10 and all(e["u"] == "nginx" for e in j["entries"]),
          f"{"an" if who[0] in "aeiou" else "a"} {who} sees the other entries: {len(j['entries'])}")
    check(IP not in r.text, f"{"an" if who[0] in "aeiou" else "a"} {who} sees no sign-in address in the list")
    check(j["cursor"] == E[-1]["__CURSOR"], f"a {who}'s cursor is the newest entry read, so live updates do not read hidden ones again")
    r = c.get("/api/journal?rng=all&lines=10")
    k = len(r.json()["entries"])
    check(k == 8, f"{"an" if who[0] in "aeiou" else "a"} {who} asking for 10 gets {k}: three times as many are read when some are hidden (10 read would leave 3)")
    r = c.get(f"/api/journal/entry?cursor={E[0]['__CURSOR']}")
    check(r.status_code == 403 and IP not in r.text, f"{"an" if who[0] in "aeiou" else "a"} {who} cannot open one of the panel's entries: {r.status_code}")
    r = c.get(f"/api/journal/entry?cursor={E[3]['__CURSOR']}")
    check(r.status_code == 200 and r.json()["m"] == "nginx line 3", f"{"an" if who[0] in "aeiou" else "a"} {who} opens another entry")
    r = c.get("/api/journal/identifiers")
    check("adminpanel-audit" not in r.json() and "nginx" in r.json(), f"a {who}'s source list leaves out the audit copy")
    r = c.get("/api/units/logs?name=adminpanel.service")
    check(r.status_code == 403 and IP not in r.text, f"{"an" if who[0] in "aeiou" else "a"} {who} cannot read the panel service's log on the Services page: {r.status_code}")
    r = c.get("/api/units/logs?name=nginx.service")
    check(r.status_code == 200 and "nginx line" in r.text, f"{"an" if who[0] in "aeiou" else "a"} {who} reads another service's log")
r = boss.get(f"/api/journal/entry?cursor={E[0]['__CURSOR']}")
check(r.status_code == 200 and IP in r.text, "an administrator opens one of the panel's entries")
check("adminpanel-audit" in boss.get("/api/journal/identifiers").json(), "an administrator's source list has the audit copy")
r = boss.get("/api/units/logs?name=adminpanel.service")
check(r.status_code == 200 and IP in r.text, "an administrator reads the panel service's log")

# the count chart (the stand-in prints every field, so the hiding is the panel's own)
v = boss.get("/api/journal/volume?rng=all").json()
check(v["total"] == 40, f"an administrator's chart counts every entry: {v['total']}")
v = viv.get("/api/journal/volume?rng=all").json()
check(v["total"] == 10, f"a viewer's chart counts only what the viewer can see: {v['total']}")

# the phone
import mobile
def pair(c, pw):
    j = c.post("/api/mobile/pair/start", json={"password": pw, "code": "123456", "name": "P", "read_only": False}).json()
    t = TestClient(app, base_url="https://testserver").post("/api/mobile/pair", json={"code": j["code"], "device": "Pixel"}).json()["token"]
    return {"Authorization": f"Bearer {t}"}
os.system(f"openssl req -x509 -newkey rsa:2048 -nodes -keyout {d}/k.pem -out {d}/c.pem -days 2 -subj /CN=test 2>/dev/null")
from pathlib import Path
mobile.CERT = Path(d + "/c.pem")
phone = TestClient(app, base_url="https://testserver")
hv, hb = pair(viv, "Viv!pass1234"), pair(boss, "Boss!pass123")
r = phone.get("/api/mobile/v1/journal?range=boot&lines=50", headers=hv)
check(r.status_code == 200 and IP not in r.text and len(r.json()["data"]["entries"]) == 10, f"the viewer's phone sees the other entries only: {r.status_code}")
r = phone.get(f"/api/mobile/v1/journal/entry?cursor={E[1]['__CURSOR']}", headers=hv)
check(r.status_code == 403, f"the viewer's phone cannot open one of the panel's entries: {r.status_code}")
r = phone.get("/api/mobile/v1/journal/sources", headers=hv)
check("adminpanel-audit" not in r.text, "the viewer's phone's source list leaves out the audit copy")
r = phone.get("/api/mobile/v1/journal?range=boot&lines=50", headers=hb)
check(r.status_code == 200 and IP in r.text, "the administrator's phone sees them")

print(f"\n{len(fails)} failed" if fails else "\nall passed")
sys.exit(1 if fails else 0)
