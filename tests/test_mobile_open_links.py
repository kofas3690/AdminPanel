"""7.9.25: Open buttons in the phone app. The container list and a container's details give "open": what the web
panel's Open buttons show (theme.js apOpenLinks), with host "" for a port published on all addresses (the phone uses
the address it reaches the panel at) and the VPN address for a port on 127.0.0.1 that Quick VPN passes on."""
import json, os, sys, tempfile, types
os.environ["ADMINPANEL_DATA"] = tempfile.mkdtemp()
sys.path.insert(0, os.getcwd())
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)
import mobilecontainers as M
L = M.open_links
check(L("3000/tcp, 0.0.0.0:3001->3001/tcp, [::]:3001->3001/tcp", "linuxserver/blender") == [{"port": 3001, "host": "", "scheme": "http", "vpn": False}],
      "blender: one link at the phone's own address for the panel; 3000 is not published")
check(L("127.0.0.1:8444->8443/tcp", "lscr.io/linuxserver/code-server:latest", {8444: "10.77.0.133:8444"}) ==
      [{"port": 8444, "host": "10.77.0.133", "scheme": "http", "vpn": True}], "code-server on the VPN: at the VPN address, http")
check(L("127.0.0.1:8081->80/tcp") == [], "this machine only: none")
check(L("0.0.0.0:8443->443/tcp, 0.0.0.0:53->53/udp")[0]["scheme"] == "https" and len(L("0.0.0.0:8443->443/tcp, 0.0.0.0:53->53/udp")) == 1, "https for 443 inside; udp left out")
check(L("192.168.1.20:9000->9000/tcp")[0]["host"] == "192.168.1.20", "a port on one address: that address")
check(L([{"container": "80/tcp", "host_ip": "0.0.0.0", "host_port": "8088"}, {"container": "80/tcp", "host_ip": "::", "host_port": "8088"},
         {"container": "53/udp", "host_ip": "", "host_port": "53"}]) == [{"port": 8088, "host": "", "scheme": "http", "vpn": False}],
      "the details' list: the same, each port once")
check(L('0.0.0.0:80->80/tcp"><script>') == [], "anything odd: nothing")

# the list and the details answer with it (only for a running container)
import containers
rows = [{"id": "a" * 64, "name": "blender", "image": "linuxserver/blender:latest", "state": "running", "status": "Up 8 seconds", "health": "",
         "project": "blender", "ports": "3000/tcp, 0.0.0.0:3001->3001/tcp, [::]:3001->3001/tcp", "icon": "blender"},
        {"id": "b" * 64, "name": "code-server", "image": "lscr.io/linuxserver/code-server:latest", "state": "running", "status": "Up 8 hours",
         "health": "", "project": "", "ports": "127.0.0.1:8444->8443/tcp", "icon": "code-server"},
        {"id": "c" * 64, "name": "nightly", "image": "alpine:3.20", "state": "exited", "status": "Exited (0)", "health": "", "project": "",
         "ports": "0.0.0.0:9999->80/tcp", "icon": None}]
containers.listing = lambda user: {"installed": True, "running": True, "version": "27.0", "containers": rows}
M._vpn = lambda: {8444: "10.77.0.133:8444"}
M.require = lambda *a, **k: None
M.reply = lambda request, data: {"ok": True, "data": data}
out = M.list_containers(types.SimpleNamespace(), "kofi", 0)
byname = {r["name"]: r for r in out["data"]["containers"]}
check(byname["blender"]["open"] == [{"port": 3001, "host": "", "scheme": "http", "vpn": False}] and byname["nightly"]["open"] == []
      and byname["code-server"]["open"][0]["host"] == "10.77.0.133", "the list: open for running containers only")
fx = os.environ.get("FIXTURE_OUT")
if fx:
    json.dump({"body": out}, open(fx, "w"), indent=1, sort_keys=True)
src = open("mobilecontainers.py").read()
check('out["open"] = open_links(out.get("ports") or []' in src, "the details too")
print("\n" + ("ALL OK" if not fails else f"{len(fails)} FAILED"))
raise SystemExit(1 if fails else 0)
