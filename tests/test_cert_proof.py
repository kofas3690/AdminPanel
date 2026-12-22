"""7.9.79: a phone keeps its pairing when the panel makes a new certificate. The phone asks POST /api/mobile/v1/cert/proof
{phone_id, nonce} without signing in, and accepts the new certificate only when the panel's HMAC (keyed with the hash of
the phone's token, which only the two of them have) is right for the certificate it saw on that connection."""
import hashlib, hmac, json, os, secrets, sys, tempfile, time
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, os.getcwd())
from pathlib import Path
import pyotp
from fastapi.testclient import TestClient
from argon2 import PasswordHasher
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)

import auth
ph = PasswordHasher(); sec = pyotp.random_base32()
auth.save_users({"boss": {"hash": ph.hash("Boss!pass123"), "totp": sec}})
auth.check_totp = lambda u, s, c: c == "123456"
import paneladmin, mobile, mobilecert as MC, audit as A
paneladmin.check_totp = auth.check_totp
def make_cert(name):
    os.system(f"openssl req -x509 -newkey rsa:2048 -nodes -keyout {d}/{name}.key -out {d}/{name}.pem -days 2 -subj /CN={name} 2>/dev/null")
    return Path(f"{d}/{name}.pem")
mobile.CERT = make_cert("old")
from app import app

# the same numbers as the app's own test (test/cert_proof_test.dart), so both sides compute the same proof
H = hashlib.sha256(b"test-token-0123456789").hexdigest()
check(H == "93b01915ef217ed9eb776b2e473270b00418b7bfc8c89d30696ece5eb5d91240", "the key is the token's SHA-256, as lower-case hex text")
check(MC.proof(H, "a1b2c3d4e5f6", "00112233445566778899aabbccddeeff", "0FC5C6317A65B0C1" + "A" * 48)
      == "8aa43b838c88f1f2a5c516288172cc5755f1a6ff4e8ef623e4edd2ca47c401b6", "the proof for the shared test numbers")

web = TestClient(app, base_url="https://testserver", client=("203.0.113.7", 4444))
assert web.post("/api/login", json={"username": "boss", "password": "Boss!pass123", "code": "123456"}).status_code == 200
j = web.post("/api/mobile/pair/start", json={"password": "Boss!pass123", "code": "123456", "name": "Pixel", "read_only": False}).json()
pr = TestClient(app, base_url="https://testserver", client=("198.51.100.9", 5555)).post("/api/mobile/pair", json={"code": j["code"], "device": "Pixel"}).json()
token, pid = pr["token"], pr["phone_id"]
old_fp = mobile.fingerprint()

# the panel makes a new certificate
mobile.CERT = make_cert("new")
new_fp = mobile.fingerprint()
check(new_fp != old_fp and len(new_fp) == 64, "a new certificate, a new fingerprint")
anon = TestClient(app, base_url="https://testserver", client=("198.51.100.9", 5555))     # no token: the phone cannot trust this connection yet
P = "/api/mobile/v1/cert/proof"
nonce = secrets.token_hex(16)
r = anon.post(P, json={"phone_id": pid, "nonce": nonce})
dd = r.json().get("data") or {}
key = hashlib.sha256(token.encode()).hexdigest()
want = hmac.new(key.encode(), f"adminpanel-cert-proof-v1|{pid}|{nonce}|{new_fp}".encode(), hashlib.sha256).hexdigest()
check(r.status_code == 200 and dd.get("fingerprint") == new_fp and hmac.compare_digest(dd.get("proof", ""), want), f"the panel proves its new certificate: {r.text[:200]}")
check(token not in r.text and key not in r.text, "neither the token nor its hash is in the answer")
# someone in between with a certificate of their own: the panel's proof names the panel's certificate, not theirs
mitm_fp = "F" * 64
bad = hmac.new(key.encode(), f"adminpanel-cert-proof-v1|{pid}|{nonce}|{mitm_fp}".encode(), hashlib.sha256).hexdigest()
check(dd.get("proof") != bad, "the proof does not fit another certificate")
r2 = anon.post(P, json={"phone_id": pid, "nonce": secrets.token_hex(16)})
check(r2.json()["data"]["proof"] != dd["proof"], "a new nonce, a new proof (an old answer cannot be replayed)")
check(anon.post(P, json={"phone_id": pid, "nonce": "short"}).status_code == 422 and anon.post(P, json={"phone_id": "x", "nonce": nonce}).status_code == 422, "odd values: 422")
rows = [x for x in map(json.loads, A.AUDIT.read_text().splitlines()) if x.get("event") == "phone_cert_proof"]
check(len(rows) == 2 and rows[0]["phone"] == pid and rows[0]["fingerprint"] == new_fp[:16], f"recorded in the audit log: {rows[:1]}")

# a phone the panel no longer knows
other = TestClient(app, base_url="https://testserver", client=("192.0.2.77", 6666))
check(other.post(P, json={"phone_id": "0123456789ab", "nonce": nonce}).status_code == 404, "an unknown phone: 404")
codes = [other.post(P, json={"phone_id": f"{i:012x}", "nonce": nonce}).status_code for i in range(12)]
check(429 in codes, f"guessing phone ids is slowed down: {codes}")
phones = mobile.load(); phones["phones"][pid]["exp"] = int(time.time()) - 5; mobile.save(phones)
check(anon.post(P, json={"phone_id": pid, "nonce": nonce}).status_code == 404, "temporary access that ended: 404")
del phones["phones"][pid]["exp"]; mobile.save(phones)
check(anon.post(P, json={"phone_id": pid, "nonce": nonce}).status_code == 200, "and back")
phones = mobile.load(); del phones["phones"][pid]; mobile.save(phones)
check(anon.post(P, json={"phone_id": pid, "nonce": nonce}).status_code == 404, "an unpaired phone: 404")
check(TestClient(app, base_url="https://testserver").get("/api/mobile/v1/capabilities").status_code in (401, 403), "the rest still needs a sign-in")
sh = Path("packaging/files/usr/sbin/adminpanel-setup").read_text()
check("keep their pairing" in sh, "setup's note says phones keep their pairing now")
doc = Path("docs/mobile-api-v1.md").read_text()
check("/cert/proof" in doc and "adminpanel-cert-proof-v1" in doc, "the contract describes it exactly")

if fails:
    print(f"{len(fails)} failed"); sys.exit(1)
print("all passed")
