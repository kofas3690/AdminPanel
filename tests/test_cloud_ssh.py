"""Lightsail browser SSH (6.46.0): the Security check and the self-check notice when sshd no longer trusts Lightsail's
certificate authority (the cause of CLIENT_UNAUTHORIZED in "Connect using SSH"), and stay silent on other servers."""
import contextlib, io, json, os, subprocess, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
fails = []
def check(c, m):
    if not c:
        fails.append(m); print("FAIL", m)

tmp = Path(tempfile.mkdtemp())
ca = tmp / "lightsail_instance_ca.pub"

# ---- the Security check helper
src = (ROOT / "packaging/live/sbin/adminpanel-audit").read_text()
ns = {"__name__": "helper"}
exec(compile(src.rstrip()[: -len("main()")], "adminpanel-audit", "exec"), ns)
ns["LIGHTSAIL_CA"] = str(ca)
S = {"sshd": "permitrootlogin prohibit-password\npasswordauthentication no\ntrustedusercakeys none\n", "ok": True}
real_run = ns["run"]
def fake_run(*args, timeout=15):
    if args[0] == ns["SSHD"]:
        return subprocess.CompletedProcess(args, 0 if S["ok"] else 255, S["sshd"] if S["ok"] else "", "")
    return subprocess.CompletedProcess(args, 1, "", "")
ns["run"] = fake_run

def items():
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        ns["cmd_run"]()
    return {i["id"]: i for i in json.loads(out.getvalue())["items"]}

check("cloud_ssh" not in items(), "not a Lightsail server (no CA file): the check is left out")
ca.write_text("ssh-rsa AAAA test\n")
i = items()["cloud_ssh"]
check(i["status"] == "warn" and "CLIENT_UNAUTHORIZED" in i["detail"] and f"TrustedUserCAKeys {ca}" in i["detail"] and "50-lightsail.conf" in i["detail"],
      f"sshd does not trust it: a warning with the fix: {i}")
S["sshd"] = S["sshd"].replace("trustedusercakeys none", f"trustedusercakeys {ca}")
check(items()["cloud_ssh"]["status"] == "ok", "sshd trusts it: ok")
S["sshd"] = S["sshd"].replace(f"trustedusercakeys {ca}", "trustedusercakeys /etc/ssh/some_other_ca.pub")
check(items()["cloud_ssh"]["status"] == "warn", "another CA is not Lightsail's")
S["ok"] = False
i = items()["cloud_ssh"]
check(i["status"] == "warn" and "Could not read" in i["detail"], "sshd settings unreadable: says so")
check(all(k in items() for k in ("ssh_root", "firewall", "time")), "the other checks are still there")
sys.path.insert(0, str(ROOT)); os.environ.setdefault("ADMINPANEL_DATA", str(tmp))
import seccheck
check("/sshd.html" in seccheck.LINKS, "the Security check page keeps the warning's link to the SSH server page")

# ---- the self-check (the shell lines themselves, with a stand-in sshd)
sc = (ROOT / "packaging/files/usr/sbin/adminpanel-selfcheck").read_text()
start = sc.index("lsca=/etc/ssh/lightsail_instance_ca.pub")
block = sc[start: sc.index("\nfi\n", sc.index('if [ -f "$lsca" ]', start)) + 4]
fakebin = tmp / "bin"; fakebin.mkdir()
(fakebin / "sshd").write_text('#!/bin/sh\ncat "$FAKE_SSHD"\n'); (fakebin / "sshd").chmod(0o755)
def selfcheck(sshd_out, ca_exists=True):
    f = tmp / "sshd_T"; f.write_text(sshd_out)
    path = str(ca if ca_exists else tmp / "missing.pub")
    script = 'ok() { echo "PASS $*"; }; note() { echo "WARN $*"; }\n' + block.replace("/etc/ssh/lightsail_instance_ca.pub", path, 1)
    r = subprocess.run(["bash", "-c", script], capture_output=True, text=True, env={"PATH": f"{fakebin}:/usr/bin:/bin", "FAKE_SSHD": str(f)})
    return r.stdout.strip()
out = selfcheck(f"port 22\ntrustedusercakeys {ca}\n")
check(out.startswith("PASS Lightsail browser SSH"), f"self-check, trusted: {out}")
out = selfcheck("port 22\ntrustedusercakeys none\n")
check(out.startswith("WARN Lightsail browser SSH will fail") and "50-lightsail.conf" in out and "sshd -t" in out, f"self-check, not trusted: {out}")
check(selfcheck("trustedusercakeys none\n", ca_exists=False) == "", "self-check, not Lightsail: nothing printed")

print("\n".join(fails) if fails else "cloud ssh ok")
sys.exit(1 if fails else 0)
