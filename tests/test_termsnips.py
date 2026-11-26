"""Terminal snippets (6.53.0): each administrator's own saved commands. Only text, only for administrators, never from
a phone, limited in number and shape, and the audit log never holds the command itself."""
import os, sys, tempfile
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, os.getcwd())
import pyotp
from fastapi.testclient import TestClient
from argon2 import PasswordHasher
import auth
ph = PasswordHasher(); sec = pyotp.random_base32()
auth.save_users({"boss": {"hash": ph.hash("Boss!pass123"), "totp": sec}, "boss2": {"hash": ph.hash("Boss2!pass123"), "totp": sec},
                 "ops": {"hash": ph.hash("Ops!pass1234"), "totp": sec, "role": "operator"},
                 "eye": {"hash": ph.hash("Eye!pass1234"), "totp": sec, "role": "viewer"}})
auth.check_totp = lambda u, s, c: c.isdigit() and len(c) == 6
from app import app
import termsnips, audit as auditmod
fails = []
def check(c, m):
    if not c:
        fails.append(m); print("FAIL", m)
def web(u, p):
    c = TestClient(app, base_url="https://testserver", client=("203.0.113.7", 4444))
    assert c.post("/api/login", json={"username": u, "password": p, "code": "123456"}).status_code == 200
    return c
boss, boss2, ops, eye = web("boss", "Boss!pass123"), web("boss2", "Boss2!pass123"), web("ops", "Ops!pass1234"), web("eye", "Eye!pass1234")
S = "/api/terminal/snippets"

check(boss.get(S).json() == {"snippets": [], "max": 30}, "empty at first")
r = boss.post(S, json={"name": "Disk use", "cmd": "df -h /"})
j = r.json()
check(r.status_code == 200 and [(x["name"], x["cmd"]) for x in j["snippets"]] == [("Disk use", "df -h /")], f"added: {j}")
sid = j["snippets"][0]["id"]
check(len(sid) == 12, "a random id")
check(boss2.get(S).json()["snippets"] == [], "another administrator does not see it")
check(boss2.delete(f"{S}/{sid}").status_code == 404 and len(boss.get(S).json()["snippets"]) == 1, "nor delete it")

check(boss.post(S, json={"name": "disk USE", "cmd": "df"}).status_code == 409, "a name used twice (any case) is refused")
for bad in ({"name": "x", "cmd": "echo a\nrm -rf /"}, {"name": "x", "cmd": "echo\ta"}, {"name": "x", "cmd": "a\x1b[2J"},
            {"name": "two\nlines", "cmd": "ls"}, {"name": " ", "cmd": "ls"}, {"name": "x", "cmd": "   "}):
    r = boss.post(S, json=bad)
    check(r.status_code == 400, f"refused {bad!r}: {r.status_code}")
check(boss.post(S, json={"name": "x" * 41, "cmd": "ls"}).status_code == 422, "a long name is refused")
check(boss.post(S, json={"name": "x", "cmd": "y" * 1001}).status_code == 422, "a long command is refused")

r = boss.put(f"{S}/{sid}", json={"name": "Disk", "cmd": "df -h"})
check(r.status_code == 200 and r.json()["snippets"][0]["cmd"] == "df -h" and r.json()["snippets"][0]["id"] == sid, "changed in place")
check(boss.put(f"{S}/nope", json={"name": "a", "cmd": "b"}).status_code == 404, "changing a missing one: 404")

for i in range(29):
    boss.post(S, json={"name": f"s{i}", "cmd": f"echo {i}"})
r = boss.post(S, json={"name": "one too many", "cmd": "true"})
check(r.status_code == 409 and "30" in r.json()["detail"], "at most 30")
r = boss.delete(f"{S}/{sid}")
check(r.status_code == 200 and len(r.json()["snippets"]) == 29, "deleted")
check(boss.delete(f"{S}/{sid}").status_code == 404, "gone is gone")

for who, c in (("operator", ops), ("viewer", eye)):
    check(c.get(S).status_code == 403 and c.post(S, json={"name": "a", "cmd": "b"}).status_code == 403, f"an {who} cannot use snippets")
check(TestClient(app, base_url="https://testserver").get(S).status_code == 401, "signed out: 401")

boss.post(S, json={"name": "secret one", "cmd": "mysql -pHUNTER2SECRET"})
log = auditmod.AUDIT.read_text()
check("terminal_snippet_added" in log and "secret one" in log and "HUNTER2SECRET" not in log, "the audit log has the name and length, never the command")

js = open("static/page/terminal.js").read(); html = open("static/terminal.html").read()
snip = js[js.index("---- saved snippets"):]
check('id="tsnips"' in html and 'id="tssave"' in html and "/api/terminal/snippets" in snip, "the page has the list and Save")
check("tline.value = s.cmd" in snip and "sendRaw" not in snip, "tapping a snippet only fills the box")
check("confirm(" not in snip and "alert(" not in snip and "Sure?" in snip, "deleting asks with a second tap, not a browser dialog")
check("textContent = s.cmd" in snip and "innerHTML" not in js, "snippets are shown as text")
css = open("static/app.css").read()
check(".termmore details { flex: 1 1 100%; min-width: 0; max-width: 100%; }" in css, "a long command never widens the page (found trying it on a phone-sized screen)")
print("\n".join(fails) if fails else "terminal snippets ok")
sys.exit(1 if fails else 0)
