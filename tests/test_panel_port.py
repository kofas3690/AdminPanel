"""7.9.76: change the panel's port from the web (Panel access page), with the old port kept answering for 14 days.

adminpanel-setup is run for real here, in a sandbox: its paths point into a temporary folder and nginx, ss, systemctl,
openssl, the firewall helper and the rest are stand-ins on the PATH. That checks the part that matters most: after a
move the site listens on both ports, the old one is recorded with its end, a second move or tls-close-old drops it (and
its firewall rules), and an expired one is dropped on the next run. Then the root helper (adminpanel-panelport) with a
stand-in adminpanel-setup, the panel's API (administrators, password and code, the audit log, not closing the port you
are on), the banner, and the phone's summary."""
import json, os, re, subprocess, sys, tempfile, time
from pathlib import Path
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
ST = Path(tempfile.mkdtemp()); os.environ["ADMINPANEL_STATE"] = str(ST)
sys.path.insert(0, os.getcwd())
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)

# ---------------------------------------------------------------- adminpanel-setup, in a sandbox
SB = Path(tempfile.mkdtemp())
FAKE = SB / "bin"; FAKE.mkdir()
for sub in ("share/nginx", "etc/nginx/sites-available", "etc/nginx/sites-enabled", "etc/nginx/snippets", "etc/nginx/conf.d", "state", "ssl"):
    (SB / sub).mkdir(parents=True, exist_ok=True)
for f in ("site.conf.tmpl", "adminpanel-upload.conf", "adminpanel-disks.conf"):
    (SB / "share/nginx" / f).write_text(Path("packaging/files/usr/share/adminpanel/nginx", f).read_text())
(SB / "ssl/a.crt").write_text("CERT"); (SB / "ssl/a.key").write_text("KEY")
LOG = SB / "calls.log"
def fake(name, body):
    p = FAKE / name; p.write_text("#!/bin/bash\n" + body + "\n"); p.chmod(0o755)
fake("id", 'echo 0')
fake("nginx", f'echo "nginx $*" >> {LOG}; exit 0')
fake("ss", 'exit 0')
fake("systemctl", f'echo "systemctl $*" >> {LOG}; exit 0')
fake("openssl", 'exit 0')                              # the existing certificate is valid (and --keep-cert skips it)
fake("hostname", 'case "$1" in -I) echo "192.0.2.5";; -f) echo box.example;; *) echo box;; esac')
fake("ip", 'exit 0')
fake("ufw", 'exit 1')
fwh = SB / "adminpanel-ufw"; fwh.write_text(f'#!/bin/bash\necho "ufw-helper $*" >> {LOG}\nexit 0\n'); fwh.chmod(0o755)
src = Path("packaging/files/usr/sbin/adminpanel-setup").read_text()
src = (src.replace("export PATH=/usr/local/sbin:", f"export PATH={FAKE}:/usr/local/sbin:")
          .replace('PY="$APP/.venv/bin/python"', f'PY="{sys.executable}"')
          .replace("SHARE=/usr/share/adminpanel", f"SHARE={SB}/share")
          .replace("CERT=/etc/ssl/certs/adminpanel.crt", f"CERT={SB}/ssl/a.crt").replace("KEY=/etc/ssl/private/adminpanel.key", f"KEY={SB}/ssl/a.key")
          .replace("STATE=/var/lib/adminpanel", f"STATE={SB}/state")
          .replace("/usr/local/sbin/adminpanel-ufw", str(fwh))
          .replace("/etc/nginx/", f"{SB}/etc/nginx/")
          .replace("/etc/ssl/", f"{SB}/ssl/")           # 7.9.78: making a certificate writes there; as a normal user that failed
          .replace("/proc/net/if_inet6", f"{SB}/no-ipv6"))
SETUP = SB / "adminpanel-setup"; SETUP.write_text(src); SETUP.chmod(0o755)
SITE = SB / "etc/nginx/sites-available/adminpanel.conf"
def setup(*a):
    LOG.write_text("")
    r = subprocess.run(["bash", str(SETUP), *a], capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL,
                       env={"PATH": "/usr/bin:/bin", "HOME": str(SB)})
    return r.returncode, r.stdout + r.stderr
def listens():
    return sorted(int(x) for x in re.findall(r"^\s*listen (\d+) ssl;", SITE.read_text(), re.M))
def old_file():
    p = SB / "state/port-old"
    return p.read_text().split() if p.exists() else None

(SB / "state/port").write_text("8443\n")
rc, out = setup("panel-port", "9443")
check(rc == 0, f"panel-port 9443 works: {out[-400:]}")
check(listens() == [8443, 9443], f"the site listens on the new port and still on the old one: {listens()}")
check((SB / "state/port").read_text().strip() == "9443", "the panel's port is the new one")
of = old_file()
check(of is not None and of[0] == "8443" and abs(int(of[1]) - (time.time() + 14 * 86400)) < 120, f"the old port is kept 14 days: {of}")
check("@LISTENOLD@" not in SITE.read_text() and "X-Panel-Port $server_port" in SITE.read_text(), "no placeholder left, and nginx tells the panel the port")
check("ufw-helper panel-port-move 8443 9443" in LOG.read_text(), "the firewall's rules are made again for the new port (kept for the old while nginx listens there)")
check("systemctl restart adminpanel.service" not in LOG.read_text(), "from the web, the panel itself is not restarted")
check("keeps working until" in out and "tls-close-old" in out, "it says how long the old port works, and how to close it")
rc, out = setup("panel-port", "10443")
check(rc == 0 and listens() == [9443, 10443] and old_file()[0] == "9443", f"a second move keeps the port just left, not the first: {listens()} {old_file()}")
check("ufw-helper panel-port-move 8443 10443" in LOG.read_text(), f"and the first old port's rules go: {LOG.read_text()}")
rc, out = setup("tls-close-old")
check(rc == 0 and listens() == [10443] and old_file() is None, f"tls-close-old stops answering on the old port: {listens()}")
check("ufw-helper panel-port-move 9443 10443" in LOG.read_text(), "and its firewall rules go")
rc, out = setup("panel-port", "9443")
(SB / "state/port-old").write_text(f"10443 {int(time.time()) - 10}\n")
rc, out = setup("panel-port", "9443")
rc, out = setup("tls", "--keep-cert")
check(rc == 0 and listens() == [9443] and old_file() is None, f"an old port whose time is over is dropped on the next run: {listens()} {old_file()}")
rc, out = setup("panel-port", "8443")
rc, out = setup("panel-port", "9443")
check(listens() == [8443, 9443], f"moving back to the old port: no second listen on it: {listens()}")
rc, out = setup("tls", "--port", "10443", "--close-old")
check(rc == 0 and listens() == [10443] and old_file() is None, f"tls --close-old moves without keeping the old port (this run may make a certificate): {rc} {out[-300:]}")
for bad in ("22", "80", "8000"):
    rc, out = setup("panel-port", bad)
    check(rc != 0 and "kept for" in out, f"port {bad} is refused")
(SB / "etc/nginx/sites-enabled/shop.conf").write_text("server {\n    listen 7443 ssl;\n}\n")
rc, out = setup("panel-port", "7443")
check(rc != 0 and "another website in nginx" in out and listens() == [10443], f"a port another nginx site uses is refused, nothing changes: {listens()} {out[-200:]}")
rc, out = setup("panel-port", "443")
check(rc == 0, "443 is fine when no other site uses it (only 7443 is taken)")
check(subprocess.run(["bash", "-n", "packaging/files/usr/sbin/adminpanel-setup"]).returncode == 0, "the setup script parses")

# ---------------------------------------------------------------- the root helper
H = SB / "adminpanel-panelport"
hsrc = Path("packaging/live/sbin/adminpanel-panelport").read_text()
check(hsrc.startswith("#!/usr/bin/python3 -I\n"), "the helper runs isolated")
HST = SB / "hstate"; HST.mkdir()
FS = SB / "fake-setup"
FS.write_text(f'#!/bin/bash\necho "setup $*" >> {LOG}\nif [ "$1" = panel-port ]; then echo "$2" > {HST}/port; echo "8443 $(( $(date +%s) + 1209600 ))" > {HST}/port-old; echo "NOTE: port 8443 keeps working"; fi\n'
              f'if [ "$1" = tls-close-old ]; then rm -f {HST}/port-old; fi\nif [ "$2" = 7443 ]; then echo "ERROR: port 7443 is already used by another website in nginx" >&2; exit 1; fi\n')
FS.chmod(0o755)
H.write_text(hsrc.replace('SETUP = "/usr/sbin/adminpanel-setup"', f'SETUP = "{FS}"').replace('STATE = "/var/lib/adminpanel"', f'STATE = "{HST}"'))
def helper(*a):
    r = subprocess.run([sys.executable, "-I", str(H), *a], capture_output=True, text=True, timeout=30)
    return r.returncode, r.stdout, r.stderr
(HST / "port").write_text("8443\n")
rc, o, e = helper("status")
check(rc == 0 and json.loads(o) == {"port": 8443, "old": None, "until": None}, f"status: {o}")
for bad in ("22", "80", "8000", "70000", "abc", "1023", "8443"):
    LOG.write_text("")
    rc, o, e = helper("move", bad)
    check(rc != 0 and not LOG.read_text(), f"move {bad} is refused before setup runs: {e.strip()[:80]}")
rc, o, e = helper("move", "7443")
check(rc == 1 and e.strip() == "port 7443 is already used by another website in nginx", f"setup's own error comes back: {e!r}")
rc, o, e = helper("move", "9443")
j = json.loads(o)
check(rc == 0 and j["port"] == 9443 and j["old"] == 8443 and j["until"] > time.time() and j["notes"] == ["NOTE: port 8443 keeps working"], f"move: {o}")
check("setup panel-port 9443" in LOG.read_text(), "through adminpanel-setup panel-port")
rc, o, e = helper("close-old")
check(rc == 0 and json.loads(o)["old"] is None and "setup tls-close-old" in LOG.read_text(), f"close-old: {o}")
rc, o, e = helper("close-old")
check(rc != 0, "nothing to close: refused")
(HST / "port-old").write_text(f"8443 {int(time.time()) - 5}\n")
rc, o, e = helper("close-old")
check(rc == 0, "an expired old port is closed too (the panel's hourly look)")
check(helper("rm", "-rf")[0] != 0, "nothing else")
sud = Path("packaging/files/usr/share/adminpanel/sudoers/adminpanel-panelport").read_text()
check("adminpanel-panelport status, /usr/local/sbin/adminpanel-panelport move *, /usr/local/sbin/adminpanel-panelport close-old" in sud, "the sudo rule allows exactly these")
check(re.search(r"^HELPERS=\(.*\bpanelport\b", Path("packaging/build.sh").read_text(), re.M) is not None, "the package carries the helper")

# ---------------------------------------------------------------- the panel's API
import pyotp
from fastapi.testclient import TestClient
from argon2 import PasswordHasher
import auth
pw = PasswordHasher(); sec = pyotp.random_base32()
auth.save_users({"boss": {"hash": pw.hash("Boss!pass123"), "totp": sec}, "eye": {"hash": pw.hash("Eye!pass1234"), "totp": sec, "role": "viewer"}})
auth.check_totp = lambda u, s, c: c == "123456"
import paneladmin, panelport as PP, audit as A
paneladmin.check_totp = auth.check_totp
from app import app
def web(u, p):
    c = TestClient(app, base_url="https://testserver", client=("203.0.113.7", 4444))
    r = c.post("/api/login", json={"username": u, "password": p, "code": "123456"}); assert r.status_code == 200, r.text
    return c
boss, eye = web("boss", "Boss!pass123"), web("eye", "Eye!pass1234")
CALLS = []
def fake_helper(*a, timeout=260):
    CALLS.append(a)
    if a[0] == "move":
        (ST / "port").write_text(a[1] + "\n"); (ST / "port-old").write_text(f"8443 {int(time.time()) + 14 * 86400}\n")
        return {"port": int(a[1]), "old": 8443, "until": int(time.time()) + 14 * 86400, "notes": ["NOTE: port 8443 keeps working"]}
    (ST / "port-old").unlink()
    return {"port": PP.current(), "old": None}
PP.helper = fake_helper
(ST / "port").write_text("8443\n")
r = eye.get("/api/panelport", headers={"X-Panel-Port": "8443"})
check(r.status_code == 200 and r.json() == {"port": 8443, "old": None, "until": None, "here": 8443, "moved": None}, f"anyone signed in sees the port: {r.text}")
STEP = {"password": "Boss!pass123", "code": "123456"}
check(eye.post("/api/panelport/move", json={"port": 9443, **STEP}).status_code == 403 and not CALLS, "a viewer cannot move it")
check(boss.post("/api/panelport/move", json={"port": 9443, "password": "Boss!pass123", "code": "000000"}).status_code == 401 and not CALLS, "a wrong code: 401, nothing ran")
check(boss.post("/api/panelport/move", json={"port": 8443, **STEP}).status_code == 400 and not CALLS, "the port it already uses: 400")
r = boss.post("/api/panelport/move", json={"port": 9443, **STEP})
check(r.status_code == 200 and r.json()["port"] == 9443 and r.json()["old"] == 8443 and r.json()["notes"] == ["NOTE: port 8443 keeps working"] and CALLS == [("move", "9443")], f"move: {r.text}")
r = boss.get("/api/panelport", headers={"X-Panel-Port": "8443"}); g = r.json()
check(g["port"] == 9443 and g["old"] == 8443 and g["here"] == 8443 and g["moved"]["port"] == 9443 and g["moved"]["until"] == g["until"], f"on the old port: moved, with the new port: {g}")
check(boss.get("/api/panelport", headers={"X-Panel-Port": "9443"}).json()["moved"] is None, "on the new port: not moved")
check(boss.get("/api/panelport", headers={"X-Panel-Port": "junk"}).json()["here"] in (None, 443), "an odd header is ignored")
r = boss.post("/api/panelport/close-old", json=STEP, headers={"X-Panel-Port": "8443"})
check(r.status_code == 400 and "old port" in r.json()["detail"] and len(CALLS) == 1, "closing the old port from the old port is refused (it would cut you off)")
r = boss.post("/api/panelport/close-old", json=STEP, headers={"X-Panel-Port": "9443"})
check(r.status_code == 200 and CALLS[-1] == ("close-old",) and PP.old() is None, f"closed from the new port: {r.text}")
check(boss.post("/api/panelport/close-old", json=STEP).status_code == 400, "nothing to close: 400")
rows = [x for x in map(json.loads, A.AUDIT.read_text().splitlines()) if x.get("event", "").startswith("panel_port")]
check([(x["event"], x["ok"]) for x in rows] == [("panel_port_move", True), ("panel_port_close_old", True)] and rows[0]["target"] == "8443 -> 9443", f"the audit log: {rows}")
check(all("Boss!pass123" not in json.dumps(x) for x in rows), "no password in the audit log")
(ST / "port-old").write_text(f"8443 {int(time.time()) - 1}\n")
check(PP.old() is None and PP.expired(), "an old port whose time is over: not answering for the panel, and due to be closed")
(ST / "port-old").write_text(f"8443 {int(time.time()) + 600}\n")

# ---------------------------------------------------------------- the phone's summary
import mobile
os.system(f"openssl req -x509 -newkey rsa:2048 -nodes -keyout {d}/k.pem -out {d}/c.pem -days 2 -subj /CN=test 2>/dev/null")
mobile.CERT = Path(d + "/c.pem")
j = boss.post("/api/mobile/pair/start", json={"password": "Boss!pass123", "code": "123456", "name": "Pixel", "read_only": False}).json()
tok = TestClient(app, base_url="https://testserver", client=("198.51.100.9", 5555)).post("/api/mobile/pair", json={"code": j["code"], "device": "Pixel 8"}).json()["token"]
ph = TestClient(app, base_url="https://testserver", client=("198.51.100.9", 5555)); ph.headers.update({"Authorization": "Bearer " + tok})
s_old = ph.get("/api/mobile/summary", headers={"X-Panel-Port": "8443"}).json()
s_new = ph.get("/api/mobile/summary", headers={"X-Panel-Port": "9443"}).json()
check(s_old.get("moved", {}).get("port") == 9443 and s_old["moved"]["until"] > time.time(), f"a phone on the old port is told the new one: {s_old.get('moved')}")
check(s_new.get("moved") is None, "on the new port: nothing")

# ---------------------------------------------------------------- the pages
pj = Path("static/page/panel.js").read_text(); sj = Path("static/shell.js").read_text(); ph_html = Path("static/panel.html").read_text()
check('id="portbox"' in ph_html and "/api/panelport/move" in pj and "/api/panelport/close-old" in pj, "the Panel access page has The panel's port")
check('"/api/panelport"' in sj and "This panel moved to port " in sj, "every page shows the new address when opened on the old port")
check("panelport.start_watcher()" in Path("app.py").read_text(), "the hourly look closes an old port whose time is over")
import roles
check(roles.decide("viewer", "GET", "/api/panelport") is None and roles.decide("operator", "POST", "/api/panelport/move") is not None
      and roles.decide("viewer", "POST", "/api/panelport/close-old") is not None, "everyone may look; only administrators may change it")
check(roles.decide("admin", "POST", "/api/panelport/move", phone=True) is not None, "never from a phone")

if fails:
    print(f"{len(fails)} failed"); sys.exit(1)
print("all passed")
