"""7.9.106: this panel's own certificate, to trust on your devices: read as the panel sends it (its own port; the file as a
fallback), described (names, expiry, SHA-256 fingerprint, self-signed or not), downloadable without signing in (every
browser receives it anyway), never the key; the Certificates page has the steps for each device, the sign-in page a link."""
import os, sys, tempfile, socket, ssl, threading, subprocess
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, os.getcwd())
from pathlib import Path
from argon2 import PasswordHasher
from fastapi.testclient import TestClient
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)

cert, key = Path(d) / "c.pem", Path(d) / "k.pem"
subprocess.run(["openssl", "req", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:prime256v1", "-nodes", "-days", "365", "-keyout", str(key),
                "-out", str(cert), "-subj", "/CN=testserver1", "-addext", "subjectAltName=IP:127.0.0.1,IP:192.168.109.133,DNS:testserver1"],
               check=True, capture_output=True)
other = Path(d) / "o.pem"
subprocess.run(["openssl", "req", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:prime256v1", "-nodes", "-days", "30", "-keyout", str(Path(d) / "ok.pem"),
                "-out", str(other), "-subj", "/CN=served", "-addext", "subjectAltName=DNS:served.example"], check=True, capture_output=True)

import auth
ph = PasswordHasher()
auth.save_users({"boss": {"hash": ph.hash("Boss!pass123"), "totp": "x"}, "viv": {"hash": ph.hash("Viv!pass1234"), "totp": "x", "role": "viewer"}})
auth.check_totp = lambda u, s, c: c == "123456"
import panelcert, panelport
panelcert.CERT_FILE = cert
panelport.current = lambda: None
from app import app
anon = TestClient(app, base_url="https://testserver")
def login(u, p):
    c = TestClient(app, base_url="https://testserver")
    check(c.post("/api/login", json={"username": u, "password": p, "code": "123456"}).status_code == 200, f"{u} signed in")
    return c
boss, viv = login("boss", "Boss!pass123"), login("viv", "Viv!pass1234")

pem = cert.read_text()
r = anon.get("/api/certs/panel/download")
check(r.status_code == 200 and r.text.strip() == pem.strip(), "the certificate downloads without signing in (the file, with no port known)")
check(r.headers["content-type"].startswith("application/x-x509-ca-cert") and 'attachment; filename="' in r.headers["content-disposition"]
      and r.headers["content-disposition"].endswith('-adminpanel.crt"'), "as a certificate a phone offers to install, named after the server")
check("PRIVATE KEY" not in r.text and "BEGIN CERTIFICATE" in r.text, "only the certificate, never a key")
check(anon.get("/api/certs/panel").status_code in (401, 403), "what it covers needs signing in")
for who, c in (("an administrator", boss), ("a viewer", viv)):
    r = c.get("/api/certs/panel")
    j = r.json()
    check(r.status_code == 200 and j["self_signed"] is True, f"{who} reads it: self-signed")
    check(set(j["names"]) == {"testserver1", "127.0.0.1", "192.168.109.133"}, f"the names it covers: {j['names']}")
    check(360 <= j["days_left"] <= 366 and j["expires"].startswith("20"), "until when")
fp = subprocess.run(["openssl", "x509", "-in", str(cert), "-noout", "-fingerprint", "-sha256"], capture_output=True, text=True).stdout.strip().split("=", 1)[1]
check(boss.get("/api/certs/panel").json()["sha256"] == fp, f"the SHA-256 fingerprint as openssl (and phones) show it: {fp[:20]}...")

# what the panel's port actually sends wins over the file
ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); ctx.load_cert_chain(str(other), str(Path(d) / "ok.pem"))
srv = socket.socket(); srv.bind(("127.0.0.1", 0)); srv.listen(5); port = srv.getsockname()[1]
def serve():
    for _ in range(4):
        try:
            conn, _a = srv.accept()
            with ctx.wrap_socket(conn, server_side=True) as s:
                s.recv(1)
        except Exception:
            pass
threading.Thread(target=serve, daemon=True).start()
panelcert._cache.update(t=0, pem=None)
p2 = panelcert.served_pem(port=port)
check(p2 and panelcert.describe(p2)["names"] == ["served.example"], "the certificate the panel's port sends, when it can be reached")
panelcert._cache.update(t=0, pem=None)
cert.unlink()
check(anon.get("/api/certs/panel/download").status_code == 404, "none to read: 404")
panelcert._cache.update(t=0, pem=None)

# the pages
html, js, login = open("static/certs.html").read(), open("static/page/certs.js").read(), open("static/login.html").read()
check('id="trust"' in html and 'href="/api/certs/panel/download"' in html, "the Certificates page has the download")
for dev in ("Windows", "Mac", "Linux", "Firefox", "Android", "iPhone"):
    check(f"<summary>{dev}" in html, f"steps for {dev}")
check("certutil -user -addstore Root" in html and "sudo trust anchor" in html and "Certificate Trust Settings" in html, "the exact steps")
check('"/api/certs/panel"' in js and "self_signed" in js, "the page reads what it covers")
check('href="/api/certs/panel/download"' in login, "the sign-in page links to it")
print(f"\n{len(fails)} failed" if fails else "\nall passed")
sys.exit(1 if fails else 0)
