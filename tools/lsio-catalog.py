#!/usr/bin/env python3
"""Refreshes the copy of the LinuxServer.io catalog that the package carries (6.85.0), before a release:
    python3 tools/lsio-catalog.py
It downloads https://api.linuxserver.io/api/v1/images?include_config=true, keeps only the fields the app templates use
(lsiocatalog.trim) and writes packaging/files/usr/share/adminpanel/lsio-catalog.json. Commit the file if it changed.
The panel itself can also download the newest list (Containers -> From a template -> Update the list)."""
import json, os, ssl, sys, urllib.request
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault("ADMINPANEL_DATA", os.path.join(ROOT, ".cache", "lsio"))
import lsiocatalog

req = urllib.request.Request(lsiocatalog.URL, headers={"User-Agent": "AdminPanel release tools", "Accept": "application/json"})
with urllib.request.urlopen(req, timeout=60, context=ssl.create_default_context()) as r:   # nosec B310: the fixed https address lsiocatalog.URL
    data = lsiocatalog.trim(json.loads(r.read(lsiocatalog.MAX_BYTES)))
n = sum(1 for i in data["data"]["repositories"]["linuxserver"] if lsiocatalog.convert(i))
if n < 100:
    sys.exit(f"Only {n} usable images in the answer; the file was not changed.")
out = os.path.join(ROOT, "packaging/files/usr/share/adminpanel/lsio-catalog.json")
with open(out, "w") as f:
    f.write(lsiocatalog.dumps(data))
print(f"Wrote {out}: {n} usable images, list of {data['last_updated']}")
