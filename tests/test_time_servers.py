"""7.9.35: time servers of the panel's own, beside the system's (Date & time, Time servers). Found on testserver1: Ubuntu
26.04's chrony uses NTS servers only, which need TCP port 4460 out; that network blocked it, so the clock never
synchronized. Plain NTP servers (UDP 123) are added in a file of their own: a chrony sourcedir (Debian, Ubuntu), a confdir,
a marked block at the end of chrony.conf (Fedora, RHEL), or a systemd-timesyncd drop-in; "Back to the system's own" removes
only that. Checked here with stand-ins."""
import io, contextlib, json, os, sys, tempfile, types
sys.path.insert(0, os.getcwd())
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)

class Refused(Exception):
    pass

src = open("packaging/live/sbin/adminpanel-time").read()
def helper(svc, conf_text=None, sourcedir=False, confdir=False):
    H = {"__name__": "helper"}
    exec(compile(src.rstrip()[: -len("main()")], "adminpanel-time", "exec"), H)
    t = tempfile.mkdtemp() + "/"
    H["ETC"] = t
    H["die"] = lambda msg, code=2: (_ for _ in ()).throw(Refused(msg))
    H["_active_time_service"] = lambda: svc
    H["calls"] = []
    H["run"] = lambda args: (H["calls"].append(tuple(args)), "")[1]
    H["subprocess"] = types.SimpleNamespace(run=lambda args, **k: (H["calls"].append(tuple(args)),
        types.SimpleNamespace(returncode=0, stdout="^,*,192.0.2.1,2,6,377,10,0,0,0\n" if "sources" in args else "", stderr=""))[1], DEVNULL=-3)
    H["CHRONYC"] = "/bin/true"                   # stands for chronyc (the helper looks for the file)
    conf = t + "chrony.conf"
    text = conf_text if conf_text is not None else "pool ntp.ubuntu.com iburst nts\n"
    if sourcedir:
        text += f"sourcedir /run/chrony-dhcp\nsourcedir {t}chrony/sources.d\n"
    if confdir:
        text += f"confdir {t}chrony/conf.d\n"
    open(conf, "w").write(text)
    H["CHRONY_CONFS"] = (conf,)
    H["TIMESYNCD_DROPIN"] = t + "timesyncd.conf.d/50-adminpanel.conf"
    import time as _t
    _t.sleep = lambda s: None
    return H, t, conf
def run(H, fn, *a):
    o = io.StringIO()
    try:
        with contextlib.redirect_stdout(o):
            H[fn](*a)
        return json.loads(o.getvalue().strip().splitlines()[-1]), ""
    except Refused as e:
        return None, str(e)

# ---- Ubuntu: chrony with a sourcedir
H, t, conf = helper("chrony", sourcedir=True)
out, err = run(H, "cmd_servers", ["pool.ntp.org", "Time.Cloudflare.com", "0.pool.ntp.org"])
f = t + "chrony/sources.d/adminpanel.sources"
txt = open(f).read() if os.path.exists(f) else ""
check(out and "pool pool.ntp.org iburst\n" in txt and "server time.cloudflare.com iburst\n" in txt and "pool 0.pool.ntp.org iburst\n" in txt,
      f"a file in its sourcedir (the /run one passed over): {txt!r} {err}")
check(("/bin/true", "reload", "sources") in H["calls"] and not [c for c in H["calls"] if "restart" in c], "chrony reloads its sources, no restart")
check(open(conf).read().count("adminpanel") == 0, "chrony.conf itself is not touched")
check(out["servers"] == ["pool.ntp.org", "time.cloudflare.com", "0.pool.ntp.org"] and out["where"] == f and out["reached"] is True, f"what it says: {out}")
check(("/bin/true", "makestep") in H["calls"], "the clock is stepped once a new server answers")
out, err = run(H, "cmd_servers", [])
check(out and not os.path.exists(f) and out["servers"] == [], "back to the system's own: the file goes")

# ---- a confdir
H, t, conf = helper("chrony", confdir=True)
out, err = run(H, "cmd_servers", ["pool.ntp.org"])
check(out and os.path.exists(t + "chrony/conf.d/adminpanel.conf") and [c for c in H["calls"] if c[:2] == ("/usr/bin/systemctl", "restart")], f"a confdir: its own file, and a restart: {err}")

# ---- Fedora, RHEL: no sourcedir or confdir under /etc: a marked block
orig = "pool 2.rhel.pool.ntp.org iburst\nsourcedir /run/chrony-dhcp\ndriftfile /var/lib/chrony/drift\n"
H, t, conf = helper("chrony", conf_text=orig)
out, err = run(H, "cmd_servers", ["pool.ntp.org"])
c1 = open(conf).read()
check(out and c1.startswith(orig) and "# AdminPanel time servers (7.9.35): begin\n" in c1 and "pool pool.ntp.org iburst\n" in c1 and c1.rstrip().endswith(": end"),
      f"a marked block at the end: {c1!r} {err}")
check(open(conf + ".adminpanel-orig").read() == orig, "the file as it was is kept beside it")
out, err = run(H, "cmd_servers", ["time.google.com"])
c2 = open(conf).read()
check(c2.count(": begin") == 1 and "time.google.com" in c2 and "pool.ntp.org" not in c2.replace("2.rhel.pool.ntp.org", ""), "set again: the block is replaced, not added twice")
check(out["servers"] == ["time.google.com"] and out["where"] == conf, f"read back from the block: {out}")
out, err = run(H, "cmd_servers", [])
check(open(conf).read() == orig, "back to the system's own: the file is as it was")

# ---- systemd-timesyncd
H, t, conf = helper("systemd-timesyncd")
out, err = run(H, "cmd_servers", ["pool.ntp.org", "time.google.com"])
d = open(H["TIMESYNCD_DROPIN"]).read()
check(out and "[Time]\nNTP=pool.ntp.org time.google.com\n" in d and ("/usr/bin/systemctl", "restart", "systemd-timesyncd.service") in H["calls"], f"a timesyncd drop-in: {d!r}")
check(out["servers"] == ["pool.ntp.org", "time.google.com"], "read back")
out, err = run(H, "cmd_servers", [])
check(out and not os.path.exists(H["TIMESYNCD_DROPIN"]), "and removed")

# ---- refused
H, t, conf = helper("chrony", sourcedir=True)
for names, why in ((["a b"], "not a host name"), (["pool.ntp.org;reboot"], "not a host name"), (["x"] * 6, "At most 5"), (["-o"], "not a host name"),
                   (["localhost"], "not a host name")):
    out, err = run(H, "cmd_servers", names)
    check(out is None and why in err, f"refused: {names[:2]}: {err}")
for svc, why in (("ntpsec", "This server uses ntpsec"), ("", "Turn network time on first")):
    H2, _, _ = helper(svc)
    out, err = run(H2, "cmd_servers", ["pool.ntp.org"])
    check(out is None and why in err, f"{svc or 'no service'}: {err}")
H, t, conf = helper("chrony", sourcedir=True)
out, err = run(H, "cmd_servers", ["192.0.2.10", "2001:db8::1"])
check(out and "server 192.0.2.10 iburst" in open(t + "chrony/sources.d/adminpanel.sources").read(), "addresses work too")

# ---- the panel
import clockhealth, clock, roles
clockhealth._run = lambda args, timeout=8: (0, "^,*,192.0.2.1,2,6,377,10,0,0,0\n^,?,198.51.100.7,0,6,0,0,0,0,0\n#,-,PPS,0,4,377,0,0,0,0\n")
check(clockhealth.chrony_list() == [{"name": "192.0.2.1", "state": "*", "words": "in use"}, {"name": "198.51.100.7", "state": "?", "words": "not reached"}],
      "chrony's servers with how each is doing (a reference clock left out)")
check("add plain NTP servers (UDP port 123)" in open("clockhealth.py").read(), "the warning points to the fix")
check(roles.decide("operator", "POST", "/api/clock/servers") is not None and roles.decide("admin", "POST", "/api/clock/servers") is None
      and roles.decide("operator", "POST", "/api/clock/resync") is None, "administrators only (restarting network time stays for operators)")
seen = []
clock.call = lambda request, user, event, target, *args: (seen.append(args), {"ok": True})[1]
req = types.SimpleNamespace(client=types.SimpleNamespace(host="1.2.3.4"))
clock.set_servers(clock.Servers(servers=[" Pool.NTP.org ", ""]), req, user="boss")
clock.set_servers(clock.Servers(servers=[]), req, user="boss")
check(seen == [("servers", "set", "pool.ntp.org"), ("servers", "clear")], f"the route: {seen}")
from fastapi import HTTPException
try:
    clock.set_servers(clock.Servers(servers=["a;b"]), req, user="boss"); check(False, "refused")
except HTTPException as e:
    check(e.status_code == 400, "an odd name: 400 before the helper")
from pydantic import ValidationError
try:
    clock.Servers(servers=["a"] * 6); check(False, "six refused")
except ValidationError:
    check(True, "at most 5")
sud = open("packaging/files/usr/share/adminpanel/sudoers/adminpanel-time").read()
check("/usr/local/sbin/adminpanel-time servers *," in sud, "the sudo rule")
js, html = open("static/page/clock.js").read(), open("static/clock.html").read()
check('id="tsbox"' in html and 'id="cwplain"' in html and "function servers(d)" in js and 'setServers(["pool.ntp.org"])' in js, "the page: Time servers, and the one-click fix")
check("chrony | systemd-timesyncd" in open("packaging/build.sh").read() and "dmidecode, chrony," in open("packaging/rpm/build-rpm.sh").read(),
      "the packages bring network time (chrony or systemd-timesyncd)")
check("Time servers on the Date & time page will not work" in open("packaging/files/usr/sbin/adminpanel-selfcheck").read(), "and the self-check says when it is missing")
print("\n" + ("ALL OK" if not fails else f"{len(fails)} FAILED"))
raise SystemExit(1 if fails else 0)
