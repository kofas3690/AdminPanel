"""File manager downloads (6.47.1): the normal download, and one-time download links that work without the sign-in cookie
(for a download manager, or a file too big for the page to hold): once, for a minute, for that file, from that address,
while the sign-in and the account connection last, and only for an administrator. Every use is audited."""
import os, sys, tempfile, time, stat as st
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, os.getcwd())
import pyotp
from fastapi.testclient import TestClient
from argon2 import PasswordHasher
import auth
ph = PasswordHasher(); sec = pyotp.random_base32()
auth.save_users({"boss": {"hash": ph.hash("Boss!pass123"), "totp": sec},
                 "ops": {"hash": ph.hash("Ops!pass1234"), "totp": sec, "role": "operator"}})
auth.check_totp = lambda u, s, c: c.isdigit() and len(c) == 6
from app import app
import fs, audit as auditmod
fails = []
def check(c, m):
    if not c:
        fails.append(m); print("FAIL", m)
def web(u, p, ip="203.0.113.7"):
    c = TestClient(app, base_url="https://testserver", client=(ip, 4444))
    r = c.post("/api/login", json={"username": u, "password": p, "code": "123456"}); assert r.status_code == 200, r.text
    return c
boss, ops = web("boss", "Boss!pass123"), web("ops", "Ops!pass1234")
DATA = os.urandom(700000)
FILES = {"/home/kofas/big.iso": DATA}

class Attr:
    def __init__(self, mode, size): self.st_mode, self.st_size = mode, size
class File:
    def __init__(self, b): self.b, self.i, self.closed = b, 0, False
    def prefetch(self, *a, **k): pass
    def read(self, n):
        c = self.b[self.i:self.i + n]; self.i += len(c); return c
    def close(self): self.closed = True
class Sftp:
    def stat(self, p):
        if p == "/home/kofas": return Attr(st.S_IFDIR | 0o755, 4096)
        if p not in FILES: raise FileNotFoundError(p)
        return Attr(st.S_IFREG | 0o644, len(FILES[p]))
    def open(self, p, mode): return File(FILES[p])
    def get_channel(self):          # 7.9.15: the panel sets a time limit on the SFTP channel
        class C:
            def settimeout(self, t): pass
        return C()
    def close(self): pass
class Transport:
    active = True
    def is_active(self): return self.active
T = Transport()
class Client:
    def get_transport(self): return T
    def open_sftp(self): return Sftp()
    def close(self): pass
fs.new_sftp = lambda c: c.client.open_sftp()     # 7.9.16: the panel opens SFTP through the transport, with time limits
tok = boss.cookies.get("session")
fs.pool[(tok, "kofas")] = fs.Conn(Client(), "kofas", "/home/kofas", tok)
anon = TestClient(app, base_url="https://testserver", client=("203.0.113.7", 5000))     # a download manager: no cookie
elsewhere = TestClient(app, base_url="https://testserver", client=("198.51.100.20", 5000))
# the normal download still streams the whole file, with no caching
r = boss.get("/api/fs/download", params={"user": "kofas", "path": "/home/kofas/big.iso"})
check(r.status_code == 200 and r.content == DATA and r.headers["content-length"] == str(len(DATA)) and r.headers.get("cache-control") == "no-store",
      f"normal download: {r.status_code} {len(r.content)}")
check(boss.get("/api/fs/download", params={"user": "kofas", "path": "/home/kofas/none"}).status_code == 404, "missing file: 404")
check(boss.get("/api/fs/download", params={"user": "kofas", "path": "/home/kofas"}).status_code == 400, "a folder: 400")
check(anon.get("/api/fs/download", params={"user": "kofas", "path": "/home/kofas/big.iso"}).status_code == 401, "no cookie: the normal download is 401")
check(boss.get("/api/fs/download", params={"user": "root", "path": "/etc/shadow"}).status_code == 409, "not connected as that account: 409")

# making a link
mk = lambda c, p="/home/kofas/big.iso", u="kofas": c.post("/api/fs/link", params={"user": u}, json={"path": p})
check(ops.post("/api/fs/link", params={"user": "kofas"}, json={"path": "/home/kofas/big.iso"}).status_code == 403, "an operator cannot make a link")
check(anon.post("/api/fs/link", params={"user": "kofas"}, json={"path": "/home/kofas/big.iso"}).status_code == 401, "no sign-in: no link")
check(mk(boss, "/home/kofas/none").status_code == 404, "no link for a missing file")
check(mk(boss, "/home/kofas").status_code == 400, "no link for a folder")
check(mk(boss, u="root").status_code == 409, "no link without the account connection")
check(mk(boss, "relative").status_code == 400, "a relative path is refused")
r = mk(boss); j = r.json()
check(r.status_code == 200 and j["url"].startswith("/api/fs/get/") and j["url"].endswith("/big.iso") and j["expires_in"] == 60 and j["size"] == len(DATA), f"link made: {j}")
token = j["url"].split("/")[4]
check(len(token) >= 40, "the token is long and random")

# using it: no cookie needed, once only
r = anon.get(j["url"])
check(r.status_code == 200 and r.content == DATA and 'big.iso' in r.headers["content-disposition"], f"link works without a cookie: {r.status_code}")
r = anon.get(j["url"])
check(r.status_code == 404 and "already used" in r.json()["detail"], "a second use is refused")
check(anon.get("/api/fs/get/" + "x" * 43 + "/big.iso").status_code == 404, "an invented token is refused")

# another address, and the link is spent too (no second try from the right place)
j = mk(boss).json()
r = elsewhere.get(j["url"])
check(r.status_code == 403 and "another address" in r.json()["detail"], "another address is refused")
check(anon.get(j["url"]).status_code == 404, "a link tried from elsewhere is spent")

# expiry
j = mk(boss).json(); t = j["url"].split("/")[4]
fs.dl_links[t]["exp"] = time.time() - 1
check(anon.get(j["url"]).status_code == 404, "an expired link is refused")

# the connection dropped since
j = mk(boss).json(); T.active = False
r = anon.get(j["url"])
check(r.status_code == 409 and "Connect again" in r.json()["detail"], "connection gone: 409")
T.active = True
fs.pool[(tok, "kofas")] = fs.Conn(Client(), "kofas", "/home/kofas", tok)

# no longer an administrator
j = mk(boss).json()
u = auth.load_users(); u["boss"]["role"] = "operator"; auth.save_users(u)
check(anon.get(j["url"]).status_code == 403, "no longer an administrator: refused")
u["boss"].pop("role"); auth.save_users(u)

# signed out since
j = mk(boss).json()
rec = auth.sessions.get(tok); auth.sessions.pop(tok)
check(anon.get(j["url"]).status_code == 401, "signed out since: refused")
auth.sessions[tok] = rec

# a fresh link after all that still works, and the store does not grow without end
j = mk(boss).json()
check(anon.get(j["url"]).content == DATA, "a fresh link works")
for t in list(fs.dl_links): fs.dl_links[t]["exp"] = time.time() - 1
for _ in range(201): fs.dl_links[os.urandom(8).hex()] = {"exp": time.time() + 60}
check(mk(boss).status_code == 429, "too many waiting links: 429")
fs.dl_links.clear()

# audited
log = auditmod.AUDIT.read_text()
check('"fs_download_link"' in log and '"via": "link"' in log and '"fs_download_link_refused"' in log, "links and their use are audited")

# the page: the three ways, and the menu item
js = open("static/page/files.js").read()
check("showSaveFilePicker" in js and "BLOB_MAX = 200 * 1024 * 1024" in js and 'post("link"' in js and '"Copy download link"' in js, "the page uses the three ways and offers the link")
print("\n".join(fails) if fails else "fs links ok")
sys.exit(1 if fails else 0)
