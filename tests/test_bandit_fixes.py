import os, sys, tempfile, hashlib
os.environ["ADMINPANEL_DATA"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import chatalerts
# only http and https are ever opened for alerts, whatever an address says
for bad in ("file:///etc/passwd", "ftp://example.com/x", "gopher://x", "javascript:1", " https://x"):
    try:
        chatalerts._post(bad, {})
        raise SystemExit("opened " + bad)
    except chatalerts.ChatError as e:
        assert "http" in str(e), e
# the audit record id is unchanged by marking the hash as non-security
import mobileaudit
r = {"ts": 1, "t": 1, "user": "u", "ip": "1.2.3.4", "event": "login", "detail": {"b": 2, "a": 1}}
expect = hashlib.sha1(repr((1, "u", "1.2.3.4", "login", [("a", 1), ("b", 2)])).encode()).hexdigest()[:12]
assert mobileaudit.normalise(r, 7)["id"] == expect + "-7", mobileaudit.normalise(r, 7)["id"]
print("bandit fixes ok")
