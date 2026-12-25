"""This panel's own certificate, to trust on your devices (7.9.106).

The panel makes a self-signed certificate for this server's addresses and names when it is set up (adminpanel-setup).
Browsers show "Not secure" for it until a device trusts it. This serves that certificate, exactly as the panel sends it
to browsers (read from the panel's own port; the file as a fallback), with what it covers and its SHA-256 fingerprint,
so a person can download it, check it and trust it, with steps for each kind of device on the Certificates page.

A certificate is public: every browser that opens the panel receives it. So the download needs no sign-in, which lets the
sign-in page offer it before the warning is gone. Only the certificate is sent, never the key. With a certificate from a
real authority (Let's Encrypt), browsers trust it already, and the page says so."""
import datetime, ipaddress, socket, ssl, time
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from auth import current_user

router = APIRouter(prefix="/api/certs/panel")      # under /api/certs, which every role may read (/api/panel... is for administrators)
CERT_FILE = Path("/etc/ssl/certs/adminpanel.crt")
MAX = 64 * 1024
_cache = {"t": 0.0, "pem": None}


def served_pem(port=None):
    """The certificate the panel sends to browsers (PEM), kept a minute; None when there is none to read."""
    now = time.time()
    if _cache["pem"] and now - _cache["t"] < 60:
        return _cache["pem"]
    pem = None
    if port is None:
        try:
            import panelport
            port = panelport.current()
        except Exception:
            port = None
    if port:
        try:
            pem = ssl.get_server_certificate(("127.0.0.1", int(port)), timeout=5)
        except Exception:
            pem = None
    if not pem:
        try:
            if CERT_FILE.is_file() and CERT_FILE.stat().st_size <= MAX:
                pem = CERT_FILE.read_text(errors="replace")
        except OSError:
            pem = None
    if pem and "-----BEGIN CERTIFICATE-----" in pem:
        pem = pem[pem.index("-----BEGIN CERTIFICATE-----"):]
        end = pem.find("-----END CERTIFICATE-----")
        pem = pem[:end + len("-----END CERTIFICATE-----")] + "\n" if end > 0 else None
    else:
        pem = None
    _cache.update(t=now, pem=pem)
    return pem


def describe(pem):
    """What the certificate covers, who made it, until when, and its fingerprint (as browsers and phones show it)."""
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes
    c = x509.load_pem_x509_certificate(pem.encode())
    try:
        san = c.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
        names = [str(n) for n in san.get_values_for_type(x509.DNSName)] + [str(ipaddress.ip_address(n)) for n in san.get_values_for_type(x509.IPAddress)]
    except x509.ExtensionNotFound:
        names = []
    end = getattr(c, "not_valid_after_utc", None) or c.not_valid_after.replace(tzinfo=datetime.timezone.utc)
    fp = c.fingerprint(hashes.SHA256()).hex().upper()
    self_signed = c.issuer == c.subject
    days = (end - datetime.datetime.now(datetime.timezone.utc)).days
    return {"self_signed": self_signed, "names": names[:50], "subject": c.subject.rfc4514_string()[:200],
            "issuer": c.issuer.rfc4514_string()[:200], "expires": end.isoformat(), "days_left": days,
            "sha256": ":".join(fp[i:i + 2] for i in range(0, len(fp), 2)), "hostname": socket.gethostname()[:100]}


@router.get("")
def info(user: str = Depends(current_user)):
    pem = served_pem()
    if not pem:
        raise HTTPException(404, "The panel's certificate could not be read")
    try:
        return describe(pem)
    except Exception:
        raise HTTPException(500, "The panel's certificate could not be read")


@router.get("/download")
def download():
    """The certificate itself (no sign-in: every browser receives it anyway). application/x-x509-ca-cert lets an iPhone
    or Android phone offer to install it."""
    pem = served_pem()
    if not pem:
        raise HTTPException(404, "The panel's certificate could not be read")
    host = "".join(ch for ch in socket.gethostname() if ch.isalnum() or ch in "-.")[:60] or "server"
    return Response(pem, media_type="application/x-x509-ca-cert", headers={
        "Content-Disposition": f'attachment; filename="{host}-adminpanel.crt"', "Cache-Control": "no-store",
        "X-Content-Type-Options": "nosniff"})
