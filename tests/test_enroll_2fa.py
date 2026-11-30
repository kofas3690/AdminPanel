"""Two-step verification set-up (6.64.1): enroll_2fa.py keeps one QR code for three tries, says when a code is from the
old entry or the clock is off, and saves nothing until a code from the new entry is right."""
import json, os, re, subprocess, sys, tempfile, time
from pathlib import Path
import pyotp
ROOT = Path(__file__).resolve().parent.parent
fails = []
def check(c, m):
    if not c:
        fails.append(m); print("FAIL", m)

d = tempfile.mkdtemp()
env = {**os.environ, "ADMINPANEL_DATA": d}
sys.path.insert(0, str(ROOT))
os.environ["ADMINPANEL_DATA"] = d
from paths import USERS_FILE
OLD = pyotp.random_base32()
def reset():
    USERS_FILE.parent.mkdir(parents=True, exist_ok=True)
    USERS_FILE.write_text(json.dumps({"kofi": {"hash": "x", "totp": OLD}}))

def run(answers_for):
    """answers_for(secret) -> list of codes typed, given the secret printed on screen."""
    p = subprocess.Popen([sys.executable, "enroll_2fa.py"], cwd=ROOT, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    p.stdin.write("kofi\n"); p.stdin.flush()
    out = ""
    while "Enter this key manually:" not in out:
        line = p.stdout.readline()
        if not line:
            break
        out += line
    secret = re.search(r"manually: (\w+)", out).group(1)
    for c in answers_for(secret):
        p.stdin.write(c + "\n")
    p.stdin.close()
    out += p.stdout.read()
    p.wait(timeout=30)
    return p.returncode, out, secret

reset()
rc, out, sec = run(lambda s: [pyotp.TOTP(s).now()])
saved = json.loads(USERS_FILE.read_text())["kofi"]["totp"]
check(rc == 0 and saved == sec and "2FA enabled for kofi" in out and "delete the older AdminPanel entries" in out, f"the right code: saved: {out[-200:]}")

reset()
rc, out, sec = run(lambda s: [pyotp.TOTP(OLD).now(), pyotp.TOTP(s).at(time.time() + 300), pyotp.TOTP(s).now()])
saved = json.loads(USERS_FILE.read_text())["kofi"]["totp"]
check(out.count("Enter this key manually") == 1, "one QR code for all tries")
check("from your OLD AdminPanel entry" in out, f"a code of the old entry is recognised: {out[-600:]}")
check("this server's clock is behind your phone's" in out and "timedatectl" in out, f"a clock 5 minutes off is recognised: {out[-600:]}")
check(rc == 0 and saved == sec, "the third try, right: saved")

reset()
rc, out, sec = run(lambda s: ["123", "000000", "000001"])
check(rc != 0 and json.loads(USERS_FILE.read_text())["kofi"]["totp"] == OLD and "Your old entry still works" in out and "Type the 6 digits only" in out,
      f"three wrong codes: nothing saved, the old entry keeps working: {out[-300:]}")
setup = (ROOT / "packaging/files/usr/sbin/adminpanel-setup").read_text()
check("for try in 1 2 3; do\n        if ( cd \"$APP\" && runuser -u adminpanel -- \"$PY\" enroll_2fa.py )" not in setup and "NTPSynchronized" in setup,
      "the set-up runs it once (three tries inside) and warns about an unsynchronized clock")
print("\n".join(fails) if fails else "enroll 2fa ok")
sys.exit(1 if fails else 0)
