"""7.9.70: the phone's summary names the web page for each alert under "Needs attention", so the app (0.74.3) opens
the screen where it is dealt with when it is tapped."""
import os, sys, tempfile
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, os.getcwd())
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)
from fastapi.testclient import TestClient
from argon2 import PasswordHasher
import auth
auth.save_users({"boss": {"hash": PasswordHasher().hash("Boss!pass123"), "totp": "x"}})
auth.check_totp = lambda u, s, c: c.isdigit() and len(c) == 6
import alerts
from app import app
alerts.scan = lambda: ({}, [{"severity": "warning", "title": "A newer image", "detail": "Recreate it", "link": "/containers.html"},
                            {"severity": "critical", "title": "No link", "detail": ""},
                            {"severity": "warning", "title": "Long", "link": "/x" * 300}], [])
c = TestClient(app, base_url="https://testserver", client=("203.0.113.7", 4444))
assert c.post("/api/login", json={"username": "boss", "password": "Boss!pass123", "code": "123456"}).status_code == 200
top = c.get("/api/mobile/summary").json()["alerts"]["top"]
check([t["link"] for t in top][:2] == ["/containers.html", ""], f"each alert's page, or '' when it has none: {[t['link'] for t in top]}")
check(len(top[2]["link"]) == 200, "kept short")
check(set(top[0]) == {"severity", "title", "detail", "link"}, "only the link is new; nothing else changed")
if fails:
    raise SystemExit(f"{len(fails)} failed")
print("ALL OK")
