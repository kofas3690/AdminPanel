"""7.9.23: container resource history. The container alerts' sample of each running container (once a minute) is also
written to the panel database, by name, kept seven days, and drawn on the container's History tab: CPU (of the machine),
memory (against its limit, when it has one) and network (the rate between samples)."""
import os, sys, tempfile, time
os.environ["ADMINPANEL_DATA"] = tempfile.mkdtemp()
sys.path.insert(0, os.getcwd())
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)
import containerhistory as H, store

check(H.size("648.9MiB") == 648.9 * 1024 ** 2 and H.size("1.2kB") == 1200 and H.size("0B") == 0 and H.size("x") is None, "sizes as Docker and Podman print them")
check(H.pair("648.9MiB / 7.6GiB") == (648.9 * 1024 ** 2, 7.6 * 1024 ** 3), "memory: used and limit")
HOST = 8 * 1024 ** 3
t0 = 1_800_000_000 // 60 * 60
cs = [{"id": "a", "name": "web", "status": "running"}, {"id": "b", "name": "db", "status": "running"}, {"id": "c", "name": "old", "status": "exited"}]
for i in range(30):
    rx = 1_000_000 + i * 60_000 if i != 20 else 10_000           # at minute 20 the container started again: its totals reset
    if i > 20:
        rx = 10_000 + (i - 20) * 60_000
    stats = {"a": {"cpu": 50.0, "mem": f"{100 + i}MiB / 512MiB", "net": f"{rx}B / {rx // 2}B"},
             "b": {"cpu": 10.0, "mem": "300MiB / 7.9GiB", "net": "1kB / 1kB"}}
    H.record(t0 + i * 60, cs, stats, 4, HOST)
rows = store._conn.execute("SELECT name, COUNT(*) FROM container_metrics GROUP BY name ORDER BY name").fetchall()
check(rows == [("db", 30), ("web", 30)], f"a row a minute for each running container, none for a stopped one: {rows}")
s = H.series("web", 3600, now=t0 + 29 * 60)
check(s["step"] == 60 and len(s["points"]) == 30, f"the last hour: a point a minute ({len(s['points'])})")
check(s["points"][5]["cpu"] == 12.5, "CPU as a share of the whole machine (50 % of one core of 4 = 12.5 %)")
check(s["mem_limit"] == 512 * 1024 ** 2 and s["peak"]["mem"] == 129 * 1024 ** 2, "its memory limit, and the highest use")
check(s["points"][0]["rx"] is None and s["points"][5]["rx"] == 1000.0, "network: the rate between two samples (60 kB a minute = 1000 B/s)")
check(s["points"][20]["rx"] is None and s["points"][21]["rx"] == 1000.0, "a restart (totals back to zero) starts again, never a negative rate")
d = H.series("db", 3600, now=t0 + 29 * 60)
check(d["mem_limit"] is None, "no limit of its own (Docker reports the whole machine): no limit")
w = H.series("web", 7 * 86400, now=t0 + 29 * 60)
check(w["step"] == 2520 and len(w["points"]) <= 2, f"seven days: averaged into about 240 points ({w['step']} s)")
check(H.series("nothing", 3600, now=t0)["points"] == [], "an unknown name: nothing")
H.record(t0 + 8 * 86400, [], {}, 4, HOST)
check(store._conn.execute("SELECT COUNT(*) FROM container_metrics").fetchone()[0] == 0, "older than seven days: removed")

from fastapi import FastAPI
from fastapi.testclient import TestClient
app = FastAPI(); app.include_router(H.router); app.dependency_overrides[H.current_user] = lambda: "boss"
cl = TestClient(app)
check(cl.get("/api/containers/history", params={"name": "web", "rng": "1h"}).status_code == 200, "the API")
check(cl.get("/api/containers/history", params={"name": "../x", "rng": "1h"}).status_code == 400 and
      cl.get("/api/containers/history", params={"name": "web", "rng": "2y"}).status_code == 400, "a bad name or range: refused")

ch = open("containerhealth.py").read()
check("containerhistory.record(now, cs, stats, _ncpu(), psutil.virtual_memory().total)" in ch and
      "if any(c.get(\"status\") == \"running\" for c in cs):  # 7.9.23" in ch, "the alerts' sample writes it, also with the alerts off")
check("from containerhistory import router as ctrhistory_router" in open("app.py").read(), "the router")
check("containerhistory" in open("packaging/build.sh").read().split("MODULES=(")[1].split(")")[0].split(), "packaged")
js = open("static/page/container.js").read()
check('["history", "History"]' in js and '"/api/containers/history?name="' in js and 'maxKey: "mem_limit"' in js, "the History tab")
hj = open("static/page/history.js").read()
check("window.apHistory = function (o)" in hj and 'if (document.getElementById("hist") && document.getElementById("hrange")) window.apHistory();' in hj,
      "one drawing code for the Overview and the container")
check(".hchart {" in open("static/app.css").read() and ".hchart {" not in open("static/index.html").read(), "its styles in app.css")
print("\n" + ("ALL OK" if not fails else f"{len(fails)} FAILED"))
raise SystemExit(1 if fails else 0)
