"""7.9.132: a file shared by link, on the whole panel. Only an administrator makes, sees and cancels one; whoever has the
link gets that copy and nothing else, signed in or not; it ends at its time, its number of downloads, a cancel, or when its
maker is no administrator any more, always with the same answer; wrong passwords pause it; the token is kept nowhere."""
import io, json, os, sys, tempfile, threading, time, stat as st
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

# who may
for c, w, code in ((ops, "an operator", 403), (eye, "a viewer", 403), (anon, "nobody signed in", 401)):
    check([mk(c).status_code, c.get("/api/fs/links").status_code, c.delete("/api/fs/links/" + "a" * 32).status_code, c.post(f"/api/fs/links/{'a' * 32}/renew").status_code] == [code] * 4, f"{w}: makes, sees, cancels and renews none")
# making one
r = mk(); D = r.json(); T = D["token"]
check(r.status_code == 200 and len(T) >= 43 and D["size"] == 700000 and not D["password"] and D["most"] == 0 and 86000 < D["expires"] - time.time() <= 86400, f"made: {D}")
f = SL.DIR / D["id"]
check(copies() == [D["id"]] and f.read_bytes() == FILES[P] and st.S_IMODE(f.stat().st_mode) == 0o600 and st.S_IMODE(SL.DIR.stat().st_mode) == 0o700, "a copy that only the panel reads")
check(mk(path="/home/k").status_code == 400 and mk(path="/home/k/none").status_code == 404 and mk(password="12345").status_code == 400 and mk(hours=721).status_code == 422 and mk(hours=0).status_code == 422 and mk(most=-1).status_code == 422, "a folder, no file, a short password, a wrong time: refused")
SAYS[P] = SL.MOST_SIZE + 1; a = mk().status_code; SAYS.clear()
was = SL.MOST_SIZE; SL.MOST_SIZE = 1000; SAYS[P] = 10; b = mk().status_code; SL.MOST_SIZE = was; SAYS.clear()
free = SL.LEAVE_FREE; SL.LEAVE_FREE = 1 << 60; c_ = mk().status_code; SL.LEAVE_FREE = free
check((a, b, c_) == (413, 413, 507) and copies() == [D["id"]], f"too big, bigger than it said, a full disk: refused, and no copy left ({a} {b} {c_})")
L = boss.get("/api/fs/links").json()["links"]
check(len(L) == 1 and "token" not in L[0] and L[0]["password"] is False and two.get("/api/fs/links").json()["links"] == L, "the list has no token; every administrator sees it")
# using it
r = op(T)
check(r.status_code == 200 and r.json() == {"name": P.rsplit("/", 1)[1], "size": 700000, "expires": D["expires"], "left": None, "password": False}, f"open: only the name, the size and the time, not the folder: {r.text}")
r = go(T); url = r.json()["url"]
x = anon.get(url)
check(x.status_code == 200 and x.content == FILES[P] and x.headers["content-disposition"].startswith("attachment;") and "\n" not in x.headers["content-disposition"] and x.headers["content-type"] == "application/octet-stream" and x.headers["x-content-type-options"] == "nosniff" and x.headers["cache-control"] == "no-store", f"the file, as a download: {dict(x.headers)}")
check(anon.get(url).status_code == 404, "the download's address works once")
check(boss.get("/api/fs/links").json()["links"][0]["used"] == 1 and op(T).status_code == 200, "looking uses nothing up; a download counts")
check(go(T, c=eye).status_code == 200 and go(T, c=ops).status_code == 200 and op(T, eye).status_code == 200, "someone signed in as a viewer or operator can use a link too")
u = go(T).json()["url"]; SL._tickets[u.split("/")[4]] = (D["id"], time.time() - 1)
check(anon.get(u).status_code == 404, "a download's address ends after its minute")
SL._tickets.clear(); codes = [go(T).status_code for _ in range(21)]; SL._tickets.clear()
check(codes == [200] * 20 + [429], "not hundreds of addresses at once")
# it stays the copy
old = FILES[P]; FILES[P] = b"changed"; x = anon.get(go(T).json()["url"]); FILES[P] = old
check(x.content == old, "a later change to the file is not shared")
# a new link
r = boss.post(f"/api/fs/links/{D['id']}/renew"); T2 = r.json()["token"]
check(r.status_code == 200 and T2 != T and op(T).status_code == 404 and op(T2).status_code == 200 and copies() == [D["id"]], "a new link: the old one stops")
u = go(T2).json()["url"]; r = two.delete("/api/fs/links/" + D["id"])
gone = [op(T2), go(T2)]
check(r.status_code == 200 and [g.status_code for g in gone] == [404, 404] and copies() == [] and anon.get(u).status_code == 404, "cancelled by another administrator: the copy is gone, and an address made before too")
check(boss.delete("/api/fs/links/" + D["id"]).status_code == 404 and boss.delete("/api/fs/links/..%2f..%2fusers.json").status_code in (404, 405) and (Path(d) / "users.json").exists(), "cancelled twice, or a strange id: nothing")
never = op("nothing").json()
check(all(g.json() == never for g in gone), "an ended link and one that never was answer the same")
# number of downloads, also many at once
D = mk(most=2).json(); T = D["token"]
urls = [go(T).json()["url"] for _ in range(8)]; out = []
ts = [threading.Thread(target=lambda u=u: out.append(TestClient(app, base_url="https://testserver").get(u))) for u in urls]
[t.start() for t in ts]; [t.join() for t in ts]
good = [o for o in out if o.status_code == 200]
check(len(good) == 2 and all(o.content == FILES[P] for o in good) and op(T).status_code == 404 and copies() == [], f"two downloads: eight at once get two, both whole, and the copy goes ({len(good)})")
check(mk(path=E, most=1).status_code == 200 and op(T).json() == never, "an empty file; a used-up link answers the same")
# password
D = mk(password="open sesame", most=5).json(); T = D["token"]
r = op(T).json(); check(r["password"] and r["left"] == 5 and "open sesame" not in json.dumps(boss.get("/api/fs/links").json()), "it says that it wants a password")
codes = [go(T, "wrong").status_code for _ in range(9)] + [go(T).status_code]
check(codes == [403] * 10 and go(T, "open sesame").status_code == 429, "ten wrong ones: paused, for the right one too")
SL._wrong[D["id"]][1] = time.time() - 1
r = go(T, "open sesame"); check(r.status_code == 200 and anon.get(r.json()["url"]).status_code == 200 and D["id"] not in SL._wrong, "and after the pause it works")
# its time, its maker
check(op(T).status_code == 200, "still there")
SL.sql("UPDATE share_links SET expires=? WHERE id=?", (int(time.time()) - 1, D["id"]))
check(op(T).json() == never and D["id"] in copies(), "after its time: the same answer"); SL.sweep()
check(D["id"] not in copies(), "and its copy is deleted")
D = mk().json(); auth.save_users({**USERS, "boss": {**USERS["boss"], "role": "viewer"}})
check(op(D["token"]).json() == never, "its maker is no administrator any more: it ends")
auth.save_users(USERS)
# copies without a link; the most links
(SL.DIR / "stray").write_text("x"); SL.sweep(); a = "stray" in copies(); os.utime(SL.DIR / "stray", (1, 1)); SL.sweep()
check(a and "stray" not in copies(), "a stray copy goes after an hour")
SL.MOST_LINKS = len(SL.sql("SELECT * FROM share_links")); check(mk().status_code == 409, "not more than so many"); SL.MOST_LINKS = 50
# nothing secret is kept, and nothing else became public
D = mk(password="open sesame").json(); go(D["token"], "wrong"); anon.get(go(D["token"], "open sesame").json()["url"])
kept = b"".join(p.read_bytes() for p in Path(d).rglob("*") if p.is_file() and p.parent != SL.DIR)
import audit as auditmod
log = Path(auditmod.LOG).read_text() if hasattr(auditmod, "LOG") else kept.decode("latin-1")
check(all(s.encode() not in kept and s not in log for s in (D["token"], "open sesame")), "neither the token nor the password is in the panel's data or its audit log")
check(all(w in log for w in ("share_link_download", "share_link_wrong_password", "share_link_cancel", "share_link_new")), "each is in the audit log")
check(sorted(r.path for r in SL.public.routes) == ["/api/share/get/{ticket}/{name}", "/api/share/open", "/api/share/start"], "three public routes and no more")
s = anon.get("/share.html"); js = open("static/page/share.js").read()
check(s.status_code == 200 and "shell.js" not in s.text and "innerHTML" not in js and "location.hash" in js and "onclick=" not in s.text, "the page needs no sign-in, and shows names as text")
ngx = open("packaging/files/usr/share/adminpanel/nginx/adminpanel-upload.conf").read()
check("location ^~ /api/share/get/" in ngx and " sharelink " in open("packaging/build.sh").read(), "nginx; packaged")
print("FAIL" if fails else "ALL OK", fails)
raise SystemExit(1 if fails else 0)
