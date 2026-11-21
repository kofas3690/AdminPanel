import os, sys, tempfile
os.environ["ADMINPANEL_DATA"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import mobilebackups as M
MB = 1024 * 1024
def run(i, mb, ok=True):
    return {"t": 1_800_000_000 + i * 86400, "ok": ok, "name": "adminpanel-backup-2026110%d-030000.tar.gz" % i if ok else None, "size": mb * MB}
def snap(hist, copies=(), cfg=None, skip=None):
    st = {"config": {"schedule": "daily", "hour": 3, "keep": 7, "sources": ["/home"], "dest": "local", **(cfg or {})}, "archives": list(copies), "dest_ready": True, "free": 5 * 1024 * MB, "total": 9 * 1024 * MB}
    if skip is not None: st["skip_names"] = skip
    return M.snapshot(st, hist, now=1_800_000_000 + 40 * 86400)
# the jump that happened on the test server: about 110 MB, then 600 MB
hist = [run(1, 105), run(2, 108), run(3, 110), run(4, 601)]
s = snap(hist); t = s["size_trend"]
assert [p["size"] // MB for p in t["points"]] == [105, 108, 110, 601] and t["points"] == sorted(t["points"], key=lambda p: p["t"])
g = t["growth"]; assert g["jumped"] is True and g["typical"] == 108 * MB and g["newest"] == 601 * MB and g["ratio"] == 5.6, g
# steady sizes are not a jump; a failure or a cancelled run is not a copy
g = snap([run(1, 100), run(2, 104), {"t": 1_800_100_000, "ok": False, "error": "x"}, run(3, 99)])["size_trend"]["growth"]
assert g["jumped"] is False and g["newest"] == 99 * MB
# doubling a tiny backup is not worth a message
assert snap([run(1, 1), run(2, 1), run(3, 5)])["size_trend"]["growth"]["jumped"] is False
# too little history to say what is usual
t = snap([run(1, 100), run(2, 900)])["size_trend"]; assert t["growth"] is None and len(t["points"]) == 2
assert snap([])["size_trend"] == {"points": [], "growth": None}
# only the last ten are drawn, and "usual" is the median of the seven before the newest
many = [run(i, 100) for i in range(1, 10)] + [run(i, 100) for i in range(10, 13)]
t = snap(many)["size_trend"]; assert len(t["points"]) == 10
# copies that exist from before the helper kept a history are used too
cp = [{"name": "adminpanel-backup-20261101-030000.tar.gz", "size": 100 * MB, "t": 1_800_000_000 + 86400},
      {"name": "adminpanel-backup-20261102-030000.tar.gz", "size": 100 * MB, "t": 1_800_000_000 + 2 * 86400},
      {"name": "adminpanel-backup-20261103-030000.tar.gz", "size": 500 * MB, "t": 1_800_000_000 + 3 * 86400}]
assert snap([], cp)["size_trend"]["growth"]["jumped"] is True
# what a backup leaves out
s = snap(hist, cfg={"exclude": ["/home/kofi/Downloads", "/home/kofi/vm"]}, skip=[".vscode-server", ".cache"])
assert s["config"]["left_out"] == {"standard": [".vscode-server", ".cache"], "chosen": ["/home/kofi/Downloads", "/home/kofi/vm"]}
s = snap(hist); assert s["config"]["left_out"] == {"standard": [], "chosen": []}                      # an older helper says nothing: still a valid answer
s = snap(hist, cfg={"exclude": [5, None, "/ok"]}, skip=[7, "x"]); assert s["config"]["left_out"] == {"standard": ["x"], "chosen": ["/ok"]}
print("mobile backup trend ok")
