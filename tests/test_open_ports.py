"""7.9.15: Open links for a container's published ports (theme.js apOpenLinks), on the Containers and Compose pages,
so nobody types the server's address and the port."""
import json, subprocess
from pathlib import Path
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)
theme = Path("static/theme.js").read_text()
fn = theme[theme.index("window.apOpenLinks = function"):theme.index("/* Dark / Light theme.")]
def links(ports, hostname="192.168.109.132"):
    js = ('var location = {hostname: %s}; var window = {}; var document = {createElement: function () { return {}; }};\n' % json.dumps(hostname)
          + fn + "\nconsole.log(JSON.stringify(window.apOpenLinks(%s).map(function (a) { return [a.href, a.textContent, a.target, a.rel]; })));" % json.dumps(ports))
    r = subprocess.run(["node", "-e", js], capture_output=True, text=True)
    return json.loads(r.stdout) if r.returncode == 0 else r.stderr
l = links("0.0.0.0:8088->80/tcp, [::]:8088->80/tcp")
check(l == [["http://192.168.109.132:8088/", "Open 8088", "_blank", "noopener noreferrer"]], f"Docker's two lines for one port: one link, at the page's own address: {l}")
l = links("0.0.0.0:8443->443/tcp, 0.0.0.0:9000->9000/tcp, 0.0.0.0:53->53/udp")
check([x[0] for x in l] == ["https://192.168.109.132:8443/", "http://192.168.109.132:9000/"], f"https for 443 inside; udp skipped: {[x[0] for x in l]}")
l = links("127.0.0.1:8081->8080/tcp")
check(l == [], "a port on 127.0.0.1 only: no link (the browser cannot reach it)")
l = links("10.66.0.1:8096->8096/tcp")
check(l == [["http://10.66.0.1:8096/", "Open 8096 (VPN)", "_blank", "noopener noreferrer"]], f"a port on the VPN address opens there: {l}")
l = links("0.0.0.0:8097->80/tcp", hostname="panel.example.org")
check(l and l[0][0] == "http://panel.example.org:8097/", "a panel reached by name: the same name")
l = links("80/tcp, 8080/tcp")
check(l == [], "ports not published: no links")
l = links("0.0.0.0:8000-8001->8000-8001/tcp")
check(len(l) == 1 and l[0][0] == "http://192.168.109.132:8000/", "a range: its first port")
l = links('0.0.0.0:80->80/tcp"><script>')
check(l == [], "anything odd: no link")
check("apOpenLinks(c.ports)" in Path("static/page/containers.js").read_text() and "apOpenLinks(s.ports)" in Path("static/page/compose.js").read_text(),
      "on the Containers and Compose pages, for running containers")
print("\n" + ("ALL OK" if not fails else f"{len(fails)} FAILED"))
raise SystemExit(1 if fails else 0)
