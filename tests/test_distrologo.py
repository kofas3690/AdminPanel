import sys, os, tempfile, pathlib
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import distrologo as d
from fastapi import FastAPI
from fastapi.testclient import TestClient
t = pathlib.Path(tempfile.mkdtemp())
# 1. read_release
(t/"os").write_text('ID=linuxmint\nID_LIKE="ubuntu debian"\nNAME="Linux Mint"\nLOGO=linuxmint-logo\nVERSION_ID="22"\n')
r = d.read_release(str(t/"os")); assert r["ID"]=="linuxmint" and r["NAME"]=="Linux Mint" and "VERSION_ID" not in r
assert d.read_release("/nonexistent") == {}
# 2. candidates: LOGO first, ids, safe names only
c = d.candidates(r); assert c[0]=="linuxmint-logo" and "distributor-logo-ubuntu" in c and c[-1]=="distributor-logo"
assert d.candidates({"ID":"../../etc"}) == ["distributor-logo"]
# 3. find: search dirs, svg over png, rank by name, size cap, ignores other extensions
s = t/"icons"; (s/"a/b").mkdir(parents=True)
(s/"a/b/debian-logo.png").write_bytes(b"png"); (s/"a/b/debian-logo.svg").write_bytes(b"<svg/>"); (s/"a/b/other.svg").write_bytes(b"x"); (s/"a/b/debian-logo.txt").write_bytes(b"x")
p = d.find_logo({"ID":"debian"}, search=(str(s),), override=str(t/"ov")); assert p.name=="debian-logo.svg", p
(s/"a/b/big.svg").write_bytes(b"0"*(d.MAX_BYTES+1)); assert d.find_logo({"ID":"big"}, search=(str(s),), override=str(t/"ov")) is None
# coloured beats mono
(s/"mono").mkdir(); (s/"mono/ubuntu-logo.svg").write_bytes(b"<svg/>"); (s/"a/ubuntu-logo.svg").write_bytes(b"<svg/>")
assert "mono" not in str(d.find_logo({"ID":"ubuntu"}, search=(str(s),), override=str(t/"ov")))
# 4. override wins
(t/"ov").mkdir(); (t/"ov/debian.png").write_bytes(b"mine")
assert d.find_logo({"ID":"debian"}, search=(str(s),), override=str(t/"ov")).parent.name=="ov"
# 5. none found
assert d.find_logo({"ID":"zzz"}, search=(str(s),), override=str(t/"ov")) is None
# 6. endpoints
app = FastAPI(); app.include_router(d.router); c = TestClient(app)
d._cache["v"] = {"name":"Ubuntu","path":s/"a/b/debian-logo.svg"}; d._cache["t"] = 1e18
j = c.get("/api/distro").json(); assert j=={"name":"Ubuntu","logo":True}, j
r = c.get("/api/distro-logo"); assert r.status_code==200 and r.headers["content-type"].startswith("image/svg") and r.headers["x-content-type-options"]=="nosniff" and "sandbox" in r.headers["content-security-policy"]
d._cache["v"] = {"name":"Zed","path":None}
assert c.get("/api/distro").json()=={"name":"Zed","logo":False} and c.get("/api/distro-logo").status_code==404
print("distrologo ok")
