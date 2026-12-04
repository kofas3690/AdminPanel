"""Setup's small helps (7.2.2): the two-step step offers the panel user who has no two-step verification yet (Enter takes
it) and asks again on a name that is not a panel user, listing the users, instead of ending setup on a typo; and a
stopped SSH server is named with how to start it, by its name on each family."""
import json, os, re, subprocess, sys, tempfile
from pathlib import Path
import pyotp
ROOT = Path(__file__).resolve().parent.parent
fails = []
def check(c, m):
    if not c:
        fails.append(m); print("FAIL", m)
d = tempfile.mkdtemp(); env = {**os.environ, "ADMINPANEL_DATA": d}
sys.path.insert(0, str(ROOT)); os.environ["ADMINPANEL_DATA"] = d
from paths import USERS_FILE
USERS_FILE.parent.mkdir(parents=True, exist_ok=True)

def run(users, typed, code_for_secret=None):
    USERS_FILE.write_text(json.dumps(users))
    p = subprocess.Popen([sys.executable, "enroll_2fa.py"], cwd=ROOT, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    p.stdin.write("".join(t + "\n" for t in typed)); p.stdin.flush()
    out = ""
    while True:
        line = p.stdout.readline()
        if not line:
            break
        out += line
        if "manually:" in line:
            secret = re.search(r"manually: (\w+)", line).group(1)
            p.stdin.write((pyotp.TOTP(secret).now() if code_for_secret else "000000") + "\n" * 3); p.stdin.flush()
            break
    p.stdin.close(); out += p.stdout.read(); p.wait(timeout=60)
    return p.returncode, out, json.loads(USERS_FILE.read_text())

# the fedore/fedora case: one user, just made, without two-step verification
rc, out, u = run({"fedore": {"hash": "x"}}, ["fedora", "fedore"], code_for_secret=True)
check('Username [fedore]:' in out and '"fedora" is not a panel user. Panel users: fedore Without two-step verification: fedore' in out, f"a typo is named and the users listed: {out[:400]}")
check(rc == 0 and u["fedore"].get("totp"), "the right name the second time: set up")
rc, out, u = run({"fedore": {"hash": "x"}}, [""], code_for_secret=True)
check(rc == 0 and u["fedore"].get("totp"), "Enter takes the offered user")
# several users: the one without two-step verification is offered
rc, out, u = run({"kofi": {"hash": "x", "totp": pyotp.random_base32()}, "ama": {"hash": "x"}}, [""], code_for_secret=True)
check("Username [ama]:" in out and rc == 0 and u["ama"].get("totp"), "the user without it is offered")
# none offered when it is not clear, and three wrong names end it as before
rc, out, u = run({"kofi": {"hash": "x"}, "ama": {"hash": "x"}}, ["x", "y", "z"])
check("Username: " in out and "[" not in out.split("Username")[1][:3] and rc != 0 and "No such user" in out, f"no guess between two; three wrong names end it: {out[-200:]}")
check(out.count("is not a panel user") == 3, "each wrong name is answered")

# a stopped SSH server: how to start it, by its name
setup = (ROOT / "packaging/files/usr/sbin/adminpanel-setup").read_text()
check('Start it: sudo systemctl enable --now $([ "$FAMILY" = fedora ] && echo sshd || echo ssh)' in setup, "setup names the service to start")
sc = (ROOT / "packaging/files/usr/sbin/adminpanel-selfcheck").read_text()
check("Start it: sudo systemctl enable --now" in sc and "Install it: $INSTALL openssh-server" in sc, "the self-check too")
print("OK" if not fails else f"{len(fails)} failed")
sys.exit(1 if fails else 0)
