"""7.9.79: a phone keeps its pairing when the panel makes a new certificate (contract section 52).

A phone pins the panel's certificate (its SHA-256 fingerprint) when it pairs. `adminpanel-setup tls` makes a new one when
the old one is about to expire or lacks one of the server's addresses (a VPN joined later, a new network card); until
now every phone then had to pair again. Now the phone asks the panel to prove that the new certificate is its own,
using a secret only the two of them have, so a stranger in between cannot pass the test:

  POST /api/mobile/v1/cert/proof {phone_id, nonce}   (no sign-in: the phone cannot trust this connection yet)
  -> {fingerprint, proof}
     fingerprint  the SHA-256 of the certificate this panel serves (upper-case hex, as when pairing)
     proof        HMAC-SHA256, key = the SHA-256 (lower-case hex text) of the phone's token, which is exactly what the panel
                  stores for it, message = "adminpanel-cert-proof-v1|" + phone_id + "|" + nonce + "|" + fingerprint

The phone sends nothing secret (not its token): it computes the same HMAC itself and accepts the new fingerprint only when
the proof matches AND the fingerprint is the certificate it saw on this very connection. Someone in between, with a
certificate of their own, cannot make a proof for it (they do not know the key), and relaying the panel's proof does not
help them (it names the panel's certificate, not theirs). A phone that is unpaired, revoked, idle too long or whose
temporary access ended gets 404. Wrong phone ids count as failed attempts, so guessing ids is slowed down."""
import hashlib, hmac, re, time
from fastapi import HTTPException, Request
from pydantic import BaseModel, Field
import auth, mobile
from audit import audit
from mobileapi import router, reply

LABEL = "adminpanel-cert-proof-v1"


def proof(stored_hash, phone_id, nonce, fp):
    return hmac.new(stored_hash.encode(), f"{LABEL}|{phone_id}|{nonce}|{fp}".encode(), hashlib.sha256).hexdigest()


class Ask(BaseModel):
    phone_id: str = Field(pattern=r"^[0-9a-f]{12}$")
    nonce: str = Field(pattern=r"^[0-9a-f]{32,64}$")


@router.post("/cert/proof")
def cert_proof(body: Ask, request: Request):
    ip = request.client.host
    key = f"certproof:{ip}"
    if auth.locked(key):
        raise HTTPException(429, "Too many attempts. Try again in a few minutes.")
    with mobile.lock:
        p = mobile.load()["phones"].get(body.phone_id)
    now = time.time()
    if isinstance(p, dict):
        last = max(p.get("created", 0), (mobile.seen.get(body.phone_id) or (0,))[0], p.get("last_seen", 0))
        if now - last > mobile.IDLE_DAYS * 86400 or (p.get("exp") and now > p["exp"]):
            p = None
    if not isinstance(p, dict) or not re.fullmatch(r"[0-9a-f]{64}", str(p.get("hash", ""))):
        auth.record_failure(key)
        raise HTTPException(404, "This panel does not know that phone. Pair it again.")
    fp = mobile.fingerprint()
    if not fp:
        raise HTTPException(503, "This panel cannot read its own certificate.")
    auth.failures.pop(key, None)
    audit(p.get("user", ""), ip, "phone_cert_proof", phone=body.phone_id, fingerprint=fp[:16])
    return reply(request, {"fingerprint": fp, "proof": proof(p["hash"], body.phone_id, body.nonce, fp)})
