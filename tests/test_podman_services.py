"""7.9.17: Podman containers as systemd services (Quadlet). The Run form can make a container a service: the helper
writes /etc/containers/systemd/ap-NAME.container, systemd's generator makes ap-NAME.service from it, and start, stop,
restart, remove, limits and recreate of that container go through systemd and the file. Podman removes the container
when its service stops, so a stopped service is listed with an id of its own.

This test needs no Podman or systemd: it checks the file the helper writes (and that systemd would read every value
back exactly), and the helper's decisions with stand-ins. The same code was run against real Podman 4.9.3 with
Quadlet's own generator output in the sandbox where 7.9.17 was made."""
import contextlib, hashlib, io, json, os, re, shlex, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)

SRC = (ROOT / "packaging/live/sbin/adminpanel-docker").read_text()
src = SRC.replace("DOCKER, ENGINE = _engine()", 'DOCKER, ENGINE = "/usr/bin/podman", "podman"', 1)
g = {"__name__": "h"}
exec(compile(src[:src.rindex("\nmain()")], "h", "exec"), g)
QD = tempfile.mkdtemp()
g["QUADLET_DIR"] = QD
g["selinux_enforcing"] = lambda: False

class R:
    def __init__(self, rc=0, out="", err=""):
        self.returncode, self.stdout, self.stderr = rc, out, err
dcalls = []
def fake_docker(*a, timeout=30):
    dcalls.append(a)
    if a[:2] == ("network", "ls"):
        return R(0, "podman\nweb\n")
    if a[:1] == ("ps",):
        return R(0, "")
    if a[:1] == ("inspect",):
        return R(1, "", "no such container")
    return R(0, "")
g["docker"] = fake_docker

def call(fn, *a, stdin=None):
    out, err = io.StringIO(), io.StringIO()
    if stdin is not None:
        sys.stdin = io.StringIO(stdin)
    code = 0
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            fn(*a)
        except SystemExit as e:
            code = e.code
    return code, out.getvalue(), err.getvalue()

def systemd_words(line):
    """How systemd reads an ExecStart line that Quadlet copied the words into: specifiers (%%), then words, then $$."""
    return [w.replace("$$", "$") for w in shlex.split(line.replace("%%", "%"))]

# the file
spec = {"image": "nginx:1.27", "name": "web", "by": "boss", "restart": "unless-stopped",
        "ports": [{"host": 8080, "container": 80, "proto": "tcp", "ip": "127.0.0.1"}],
        "volumes": [{"source": "web_data", "target": "/usr/share/nginx/html"}],
        "env": [["A", 'x y $HOME %h "q" \\b end'], ["TZ", "Africa/Accra"]], "memory_mb": 256, "cpus": 1.5,
        "command": ["sh", "-c", 'echo "$A" 100%']}
t = g["quadlet_text"](spec, [("adminpanel.icon", "nginx")])
check(t.startswith("# Made by AdminPanel") and "[Container]" in t and "\nImage=docker.io/library/nginx:1.27\n" in t and "\nContainerName=web\n" in t,
      "a Quadlet .container file: the image by its full name, the container's name")
pa = re.search(r"^PodmanArgs=(.*)$", t, re.M).group(1)
words = systemd_words(pa)
check("--restart" not in words and "--name" not in words and "run" not in words and "-d" not in words,
      "no --restart (systemd restarts it) and no --name (Quadlet names it)")
check(words[:4] == ["--label", "adminpanel.created-by=boss", "--label", "adminpanel.icon=nginx"], "who made it, and its labels")
check(["-p", "127.0.0.1:8080:80/tcp"] == words[4:6] and "type=volume,source=web_data,target=/usr/share/nginx/html" in words, "ports and volumes as on docker run")
check(f'A=x y $HOME %h "q" \\b end' in words and "TZ=Africa/Accra" in words, "a value with spaces, quotes, $, % and \\ reads back exactly")
check(["--memory", "256m"] == words[words.index("--memory"):words.index("--memory") + 2] and "--cpus" in words, "limits")
ex = systemd_words(re.search(r"^Exec=(.*)$", t, re.M).group(1))
check(ex == ["sh", "-c", 'echo "$A" 100%'], f"the command reads back exactly: {ex}")
check("\nRestart=always\n" in t and "WantedBy=multi-user.target" in t, "unless-stopped: systemd restarts it and starts it at boot")
saved = json.loads(re.search(r"^# adminpanel-spec: (.*)$", t, re.M).group(1))
check(saved["spec"]["env"] == spec["env"] and saved["labels"] == [["adminpanel.icon", "nginx"]] and "service" not in saved["spec"],
      "the description is kept in the file, for changes later")

for restart, want, boot in (("no", "Restart=no", False), ("on-failure", "Restart=on-failure", True), ("always", "Restart=always", True)):
    tt = g["quadlet_text"](dict(spec, restart=restart))
    check(want in tt and ("[Install]" in tt) == boot, f"restart {restart}: {want}, " + ("started at boot" if boot else "not at boot"))
tt = g["quadlet_text"](dict(spec, restart="on-failure:5"))
check("Restart=on-failure" in tt and "StartLimitBurst=5" in tt, "on-failure:5: at most 5 starts an hour")

for bad_spec, why in ((dict(spec, name=""), "needs a name"), (dict(spec, env=[["A", "two\nlines"]]), "line break"),
                      (dict(spec, volumes=[{"source": "/etc", "target": "/x"}]), "part of the system"), (dict(spec, image="bad image"), "not an image")):
    code, out, err = call(g["quadlet_text"], bad_spec)
    check(code == 3 and why in err, f"refused: {why}")

# a new service
g["services_ok"] = lambda: False
code, out, err = call(g["cmd_run"], stdin=json.dumps(dict(spec, service=True)))
check(code == 3 and "Podman 4.5" in err, "without Quadlet (Podman before 4.5, or no systemd): refused")
code, out, err = call(g["cmd_run"], stdin=json.dumps(dict(spec, service="yes")))
check(code == 3 and "true or false" in err, "service is true or false")
g["services_ok"] = lambda: True
sc = []
state = {}
def fake_systemctl(*a, timeout=120):
    sc.append(a)
    if a[0] == "start" and a[1] == "ap-bad.service":
        return R(1, "", "Job for ap-bad.service failed")
    if a[0] == "start":
        state[a[1]] = "active"
    if a[0] == "show":
        return R(0, f"ActiveState={state.get(a[-1], 'inactive')}\nResult=success\n")
    return R(0)
g["systemctl"] = fake_systemctl
g["svc_reason"] = lambda unit, r: "the image's entry point failed"
g["stream_pull"] = lambda ref: 0
code, out, err = call(g["cmd_run"], stdin=json.dumps(dict(spec, service=True)))
p = Path(QD, "ap-web.container")
check(code == 0 and p.exists() and oct(p.stat().st_mode & 0o777) == "0o600", f"the file is written, root only (it holds the variables): {err[-200:]}")
check(sc[:2] == [("daemon-reload",), ("start", "ap-web.service")], "then systemd reads it and starts ap-web.service")
code, out, err = call(g["cmd_run"], stdin=json.dumps(dict(spec, service=True)))
check(code == 3 and "already" in err, "the same name twice: refused")
sc.clear()
code, out, err = call(g["cmd_run"], stdin=json.dumps(dict(spec, name="bad", service=True)))
check(code == 1 and "did not start: the image's entry point failed" in err and not Path(QD, "ap-bad.container").exists()
      and ("stop", "ap-bad.service") in sc, "a service that does not start: its reason, and nothing left behind")

# the list
pid = g["pseudo_id"]("ap-web.service")
check(re.fullmatch(r"[0-9a-f]{64}", pid) and pid == hashlib.sha256(b"adminpanel-service:ap-web.service").hexdigest(),
      "a stopped service's id: 64 hex digits, from its unit's name")
Path(QD, "ap-hand.container").write_text("[Container]\nImage=x\n")
Path(QD, "other.container").write_text("# Made by AdminPanel\n")
check(list(g["svc_all"]()) == ["ap-web.service"], "only the panel's own files count")
state["ap-web.service"] = "inactive"
rows = [{"id": "a" * 64, "name": "plain", "_unit": ""}]
g["svc_rows"](rows)
check(len(rows) == 2 and rows[1]["id"] == pid and rows[1]["service"] == "ap-web.service" and rows[1]["status"] == "Service stopped"
      and rows[1]["ports"] == "127.0.0.1:8080->80/tcp" and rows[1]["image"] == "docker.io/library/nginx:1.27", "a stopped service is listed")
rows = [{"id": "b" * 64, "name": "web", "_unit": "ap-web.service"}]
g["svc_rows"](rows)
check(len(rows) == 1 and rows[0]["service"] == "ap-web.service", "a running one is marked, and not listed twice")
code, out, err = call(g["known"], pid)
check(code == 0, "every command accepts a stopped service's id")

# start, stop and remove go through systemd
sc.clear()
code, out, err = call(g["cmd_action"], "start", pid)
check(code == 0 and ("start", "ap-web.service") in sc, "Start: systemctl start")
code, out, err = call(g["cmd_exec"], pid, "auto")
check(code == 3 and "not running" in err, "no console for a stopped service")
code, out, err = call(g["cmd_inspect"], pid)
d = json.loads(out)
check(d["service"] == "ap-web.service" and d["memory_limit"] == 256 * 1048576 and dict((k, h) for k, _, h in d["env"])["A"] is False,
      "its details, from the file")
code, out, err = call(g["cmd_limits"], pid, "512", "-", "always")
t2 = p.read_text()
check(code == 0 and '"--memory" "512m"' in t2 and "Restart=always" in t2 and json.loads(out)["memory_limit"] == 512 * 1048576,
      "limits and restart policy are written into the file")
code, out, err = call(g["cmd_limits"], pid, "512", "-", "always")
check(code == 3 and "Nothing to change" in err, "the same values again: nothing to change")
sc.clear()
code, out, err = call(g["cmd_remove"], pid)
check(code == 0 and not p.exists() and ("stop", "ap-web.service") in sc and ("daemon-reload",) in sc, "Remove: stopped, its file gone, systemd told")

# the panel and the page
cp = (ROOT / "containers.py").read_text()
check("service: bool = False" in cp and 'if not spec["service"]:' in cp, "the panel passes service on only when asked")
js = (ROOT / "static/page/containers.js").read_text()
html = (ROOT / "static/containers.html").read_text()
check('id="nsvc"' in html and 'data.engine === "podman" && data.services' in js and "spec.service = true" in js, "the Run form offers it with Podman and Quadlet")
check('el("span", "Service", "state grey")' in js, "a service has a Service tag in the list")
check('["Service", c.service' in (ROOT / "static/page/container.js").read_text(), "and a Service line on its details page")
print("\n" + ("ALL OK" if not fails else f"{len(fails)} FAILED"))
raise SystemExit(1 if fails else 0)
