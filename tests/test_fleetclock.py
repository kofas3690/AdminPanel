"""Whose clock is off, across the Servers page (6.67.0): the skew from another server's Date header, measured by a real
TLS request to a made-up server whose clock is 5 hours slow; the Servers page's fields; the alert and its phone event."""
import os, sys, tempfile, json, ssl, threading, time, email.utils, subprocess
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, os.getcwd())
fails = []
def check(c, m):
    if not c:
        fails.append(m); print("FAIL", m)

SHIFT = [-(5 * 3600 + 5 * 60 + 32)]
class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def date_time_string(self, timestamp=None):
        return email.utils.formatdate(time.time() + SHIFT[0], usegmt=True)
    def do_GET(self):
        b = json.dumps({"app": "adminpanel", "version": "6.66.0"}).encode()
        self.send_response(200); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b)))
        self.send_header("Connection", "close"); self.end_headers(); self.wfile.write(b)
    def log_message(self, *a):
        pass
subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-keyout", d + "/k.pem", "-out", d + "/c.pem", "-days", "2", "-subj", "/CN=member"],
               capture_output=True, check=True)
srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); ctx.load_cert_chain(d + "/c.pem", d + "/k.pem")
srv.socket = ctx.wrap_socket(srv.socket, server_side=True)
threading.Thread(target=srv.serve_forever, daemon=True).start()
URL = f"https://127.0.0.1:{srv.server_address[1]}/"

import fleet, clockhealth
st = fleet.ask(URL)
check(st["status"] == "up" and abs(st["skew"] - SHIFT[0]) <= 2, f"a member 5 hours slow: {st}")
check(fleet.skew_words(SHIFT[0]) == "5 h 5 min behind" and fleet.skew_words(150) == "2 min ahead of" and fleet.skew_words(-30) == "30 s behind", "the words")
SHIFT[0] = 1
check(abs(fleet.ask(URL)["skew"]) <= 2, "a right clock: about 0")
check(fleet.clock_skew(b"HTTP/1.1 200 OK\r\nServer: x", 0, 0) is None and fleet.clock_skew(b"HTTP/1.1 200 OK\r\nDate: soon", 0, 0) is None, "no or a bad Date header: unknown")

# the Servers page's fields
from fastapi.testclient import TestClient
from fastapi import FastAPI
from auth import current_user
app = FastAPI(); app.include_router(fleet.router); app.dependency_overrides[current_user] = lambda: "boss"
c = TestClient(app)
fp = fleet.ask(URL)["fp"]
fleet.hosts["a1b2c3d4"] = {"name": "debian1", "url": URL, "fp": fp, "by": "boss", "added": 1}
SYNCED = [True]
clockhealth.info = lambda now=None: {"available": True, "ntp": True, "synced": SYNCED[0], "service": "chrony", "rtc_offset": 0, "sources": None,
                                     "problem": "" if SYNCED[0] else "unsynced", "title": "" if SYNCED[0] else "The clock has not been synchronized for 30 minutes", "hint": ""}
SHIFT[0] = -(5 * 3600 + 5 * 60 + 32)
fleet._cache.clear()
j = c.get("/api/fleet/hosts").json()
h = j["hosts"][0]
check(h["clock_off"] is True and abs(h["skew"] - SHIFT[0]) <= 2 and j["self"]["clock"] == {"synced": True, "problem": "", "title": ""}, f"the page: {h} {j['self']}")

# the alert: from the last look only, while this server's own clock is synchronized
import alerts, mobileevents
a = [x for x in alerts.fleet_clock_alerts({})]
check(len(a) == 1 and a[0]["id"] == "fleet-clock:a1b2c3d4" and a[0]["title"] == "debian1: its clock is 5 h 5 min behind this server's"
      and a[0]["link"] == "/fleet.html", f"the alert: {a}")
check(mobileevents.classify(a[0])[:4] == ("fleet_clock", "host", "debian1", "fleet"), f"the phone event: {mobileevents.classify(a[0])}")
SYNCED[0] = False
check(alerts.fleet_clock_alerts({}) == [], "this server's own clock not synchronized: no comparison is trusted")
SYNCED[0] = True
SHIFT[0] = 30; fleet._cache.clear(); c.get("/api/fleet/hosts")
check(alerts.fleet_clock_alerts({}) == [], "within 2 minutes: no alert")
fleet._cache.clear()
check(alerts.fleet_clock_alerts({}) == [], "nothing looked at yet: no alert, and no waiting")

# the alerts start their own look every 10 minutes, in the background
fleet._clock_look[0] = 0; SHIFT[0] = -600
alerts.fleet_clock_alerts({})
for _ in range(50):
    if fleet._cache.get("a1b2c3d4"):
        break
    time.sleep(0.1)
check(len(alerts.fleet_clock_alerts({})) == 1, "the background look found the 10-minute gap")

js = open("static/page/fleet.js").read()
check("clockParts(h, s)" in js and "clockSummary(data)" in js and "innerHTML" not in js and 'id="csum"' in open("static/fleet.html").read(), "the Servers page shows it, as text")
srv.shutdown()
print("\n".join(fails) if fails else "fleet clock ok")
sys.exit(1 if fails else 0)
