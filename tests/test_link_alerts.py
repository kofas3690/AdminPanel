"""7.9.133: messages about shared links: a download of a link that asks for it is told at once, and more of them together
after ten minutes; ten wrong passwords are told for every link, once in six hours; through the channels that are on, never
with the link's secret; a channel that fails or hangs never stops a download; and links made before 7.9.133 still work."""
import io, os, sys, tempfile, threading, time, stat as st
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, os.getcwd())
import pyotp
from pathlib import Path
from fastapi.testclient import TestClient
from argon2 import PasswordHasher
import auth
ph, sec = PasswordHasher(), pyotp.random_base32()
USERS = {"boss": {"hash": ph.hash("Boss!pass123"), "totp": sec}, "two": {"hash": ph.hash("Two!pass1234"), "totp": sec},
         "ops": {"hash": ph.hash("Ops!pass1234"), "totp": sec, "role": "operator"}, "eye": {"hash": ph.hash("Eye!pass1234"), "totp": sec, "role": "viewer"}}
auth.save_users(USERS)
auth.check_totp = lambda u, s, c: c.isdigit() and len(c) == 6
from app import app
import fs, sharelink as SL
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)
def web(u, p):
    c = TestClient(app, base_url="https://testserver", client=("203.0.113.7", 4444))
    r = c.post("/api/login", json={"username": u, "password": p, "code": "123456"}); assert r.status_code == 200, r.text
    return c
boss, ops, eye, two = web("boss", "Boss!pass123"), web("ops", "Ops!pass1234"), web("eye", "Eye!pass1234"), web("two", "Two!pass1234")
anon = TestClient(app, base_url="https://testserver", client=("198.51.100.20", 5000))
FILES = {"/home/k/r\u00e9sum\u00e9 \"1\".pdf": os.urandom(700000), "/home/k/empty.txt": b""}
P, E = FILES
class Attr:
    def __init__(self, mode, size): self.st_mode, self.st_size = mode, size
class File(io.BytesIO):
    def prefetch(self, *a, **k): pass
SAYS = {}
class Sftp:
    def stat(self, p):
        if p == "/home/k": return Attr(st.S_IFDIR | 0o755, 4096)
        if p not in FILES: raise FileNotFoundError(p)
        return Attr(st.S_IFREG | 0o644, SAYS.get(p, len(FILES[p])))
    def open(self, p, mode): return File(FILES[p])
    def get_channel(self):
        class C:
            def settimeout(self, t): pass
        return C()
    def close(self): pass
class Transport:
    def is_active(self): return True
class Client:
    def get_transport(self): return Transport()
    def open_sftp(self): return Sftp()
    def close(self): pass
fs.new_sftp = lambda c: c.client.open_sftp()
tok = boss.cookies.get("session")
fs.pool[(tok, "k")] = fs.Conn(Client(), "k", "/home/k", tok)
mk = lambda c=boss, path=P, **b: c.post("/api/fs/links", params={"user": "k"}, json={"path": path, **b})
op = lambda t, c=anon: c.post("/api/share/open", json={"token": t})
go = lambda t, pw="", c=anon: c.post("/api/share/start", json={"token": t, "password": pw})
copies = lambda: sorted(x.name for x in SL.DIR.iterdir()) if SL.DIR.exists() else []


import subprocess
import mailer, chatalerts
sent, on, hold = [], {"email": True, "chat": False, "fail": False}, threading.Event(); hold.set()
def mail(subject, text, cfg=None):
    hold.wait(20)
    if on["fail"]: raise mailer.MailError("no route")
    sent.append((subject, text))
mailer.get = lambda: {"enabled": on["email"]}; mailer.send = mail
chatalerts.enabled_channels = lambda: ["telegram"] if on["chat"] else []; chatalerts.ready = lambda n, cfg=None: True
chatalerts.send = lambda n, text: sent.append((n, text))
def until(f, s=5):
    end = time.time() + s
    while time.time() < end and not f(): time.sleep(0.02)
    return f()
def down(t, pw=""): return anon.get(go(t, pw).json()["url"])
import audit as auditmod
def log(): return b"".join(p.read_bytes() for p in Path(d).rglob("*") if p.is_file() and p.parent != SL.DIR).decode("latin-1") + (Path(auditmod.LOG).read_text() if hasattr(auditmod, "LOG") else "")

# who may, and the list
D = mk().json(); i = D["id"]
check([c.put(f"/api/fs/links/{i}", json={"tell": True}).status_code for c in (ops, eye, anon)] == [403, 403, 401], "only an administrator changes it")
check(D["tell"] is False and boss.get("/api/fs/links").json()["channels"] == ["email"], "off unless asked; the list names the channels that are on")
down(D["token"]); time.sleep(0.3); check(not sent, "off: no message")
check(two.put(f"/api/fs/links/{i}", json={"tell": True}).json()["tell"] is True and boss.get("/api/fs/links").json()["links"][0]["tell"] is True and boss.put("/api/fs/links/" + "a" * 32, json={"tell": True}).status_code == 404, "switched on for a link there is")
# the first at once, the rest together
SL.TELL_EVERY = 1.5
down(D["token"]); check(until(lambda: len(sent) == 1), "a message")
s, t = sent[0]
check("was downloaded" in s and "once" in t and "from 198.51.100.20" in t and P in t and "Shared by: boss" in t and "Downloads so far: 2\n" in t and "ended" not in t, f"what it says: {s} {t}")
for _ in range(25): down(D["token"])
check(len(sent) == 1 and until(lambda: len(sent) == 2, 6), "more of them: one message, after a while")
time.sleep(0.5); s, t = sent[1]
check(len(sent) == 2 and "(25 times)" in s and "25 times" in t and t.count("198.51.100.20") == 20 and "and 5 before these" in t and "so far: 27" in t, f"with all of them in it: {t}")
down(D["token"]); n = len(sent); check(n == 2 and until(lambda: len(sent) == 3, 6) and "once" in sent[2][1], "and the next one waits its turn")
# the last one; a name that would break a message; both channels
SL.TELL_EVERY = 600; sent.clear(); on["chat"] = True
FILES["/home/k/a\nBcc: x@y.z"] = b"x"
L = mk(path="/home/k/a\nBcc: x@y.z", most=1, tell=True)
if L.status_code == 200:
    down(L.json()["token"]); check(until(lambda: len(sent) == 2) and "\n" not in sent[0][0] and "link has ended" in sent[0][1] and sent[1][0] == "telegram" and "so far: 1 of 1" in sent[1][1], f"the last one, by email and chat, on one line: {sent}")
else:
    check(L.status_code == 400, "such a name is refused"); L = mk(path=E, most=1, tell=True).json(); down(L["token"]); check(until(lambda: len(sent) == 2) and "link has ended" in sent[0][1] and sent[1][0] == "telegram" and "so far: 1 of 1" in sent[1][1], "the last one, by email and chat")
on["chat"] = False
# guessing: for every link, once in six hours
sent.clear(); D = mk(password="open sesame").json(); T = D["token"]
for _ in range(9): go(T, "bad")
time.sleep(0.2); a = len(sent); go(T, "bad")
check(a == 0 and until(lambda: len(sent) == 1) and "Wrong passwords" in sent[0][0] and "10 wrong" in sent[0][1] and "198.51.100.20" in sent[0][1], f"ten wrong passwords: a message, not before: {sent}")
SL._wrong[D["id"]] = [0, 0]
for _ in range(10): go(T, "bad")
time.sleep(0.3); check(len(sent) == 1, "again soon after: none")
SL._guessed[D["id"]] -= SL.GUESS_EVERY + 1; SL._wrong[D["id"]] = [0, 0]
for _ in range(10): go(T, "bad")
check(until(lambda: len(sent) == 2), "six hours later: again")
check(all(T not in x and "open sesame" not in x for m in sent for x in m), "never the link or its password")
# a slow or broken channel
hold.clear(); sent.clear(); D = mk(tell=True).json(); t0 = time.time(); x = down(D["token"])
check(x.status_code == 200 and x.content == FILES[P] and time.time() - t0 < 3 and not sent, "a channel that hangs: the download does not wait")
hold.set(); check(until(lambda: len(sent) == 1), "and the message goes when it can")
on["fail"] = True; D = mk(tell=True).json(); x = down(D["token"])
check(x.status_code == 200 and until(lambda: "share_link_message_failed" in log()), "a channel that fails: the download is fine, and the audit log says it")
# a panel that had 7.9.132's links
old = tempfile.mkdtemp()
code = """
import sys, time; sys.path.insert(0, '.')
import store
store._conn.execute("CREATE TABLE share_links (id TEXT PRIMARY KEY, token TEXT NOT NULL UNIQUE, name TEXT NOT NULL, path TEXT NOT NULL, account TEXT NOT NULL, size INTEGER NOT NULL, made INTEGER NOT NULL, maker TEXT NOT NULL, expires INTEGER NOT NULL, password TEXT NOT NULL, most INTEGER NOT NULL, used INTEGER NOT NULL, last INTEGER NOT NULL)")
store._conn.execute("INSERT INTO share_links VALUES ('i','t','n','p','k',1,1,'boss',9,'',0,3,0)"); store._conn.commit()
import sharelink, importlib
importlib.reload(sharelink)
r = sharelink.sql("SELECT * FROM share_links")[0]; print(r["tell"], r["used"], r["maker"])
"""
r = subprocess.run([sys.executable, "-c", code], env={**os.environ, "ADMINPANEL_DATA": old}, capture_output=True, text=True)
check(r.stdout.strip() == "0 3 boss", f"links from before keep working, with no messages: {r.stdout}{r.stderr[-300:]}")
js, html = open("static/page/files.js").read(), open("static/files.html").read()
check('id="shtell"' in html and "tell: $(\"shtell\").checked" in js and 'method: "PUT"' in js, "the page has it")
print("FAIL" if fails else "ALL OK", fails)
raise SystemExit(1 if fails else 0)
