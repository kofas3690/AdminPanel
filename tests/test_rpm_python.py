"""7.9.3, found on AlmaLinux 9: its python3 is 3.9 (dnf, semanage and firewalld are built for it), with python3.11 and
python3.12 beside it. The .rpm must accept those, use the newest one for the panel's environment, never change what
python3 means, and make the environment again when it was made with a Python that is now too old."""
import os, re, subprocess, sys, tempfile
from pathlib import Path
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)

post = Path("packaging/rpm/post.sh").read_text()
block = post[post.index("newer() {"):post.index("# 2. the Python environment")]
check("python3 -m venv" not in post and '"$PY" -m venv' in post, "the environment is made with the chosen Python")
req = re.search(r'^REQUIRES="([^"]*)"', Path("packaging/rpm/build-rpm.sh").read_text(), re.M)[1]
check(req.startswith("(python3 >= 3.10 or python3.11 or python3.12),"), f"dnf accepts python3.11 or python3.12 on the RHEL family 9: {req[:60]}")

def fake_python(path, minor):
    path.write_text(f"#!/bin/sh\n# a Python 3.{minor}\nexec {sys.executable} -c 'import sys; sys.exit(0 if (3, {minor}) >= (3, 10) else 1)'\n")
    path.chmod(0o755)

def choose(minors, system):
    d = Path(tempfile.mkdtemp())
    for m in minors:
        fake_python(d / f"python3.{m}", m)
    os.symlink(f"python3.{system}", d / "python3")
    script = "fail() { echo FAIL: $*; exit 1; }\n" + block.replace("/usr/bin/", str(d) + "/") + 'echo "$PY"\n'
    out = subprocess.run(["sh", "-c", script], capture_output=True, text=True).stdout.strip()
    return out.replace(str(d) + "/", "")

check(choose([9, 11, 12], 9) == "python3.12", "AlmaLinux 9: python3 is 3.9, the newest beside it is used")
check(choose([9, 11], 9) == "python3.11", "only 3.11 beside it")
check(choose([14], 14) == "python3", "Fedora: python3 itself")
out = choose([9], 9)
check(out.startswith("FAIL:") and "sudo dnf install python3.11" in out, f"none new enough: says what to install {out}")

# an environment made with a Python that is now too old is made again
d = Path(tempfile.mkdtemp())
fake_python(d / "python3.9", 9)
fake_python(d / "python3.11", 11)
os.symlink("python3.9", d / "python3")
app = d / "app"; (app / ".venv" / "bin").mkdir(parents=True)
os.symlink(str(d / "python3"), app / ".venv" / "bin" / "python")       # made while python3 meant 3.11, now 3.9 again
env_part = post[post.index("# 7.9.3: an environment made"):post.index('PIP="$APP/.venv/bin/pip')]
script = ("fail() { echo FAIL: $*; exit 1; }\nAPP=" + str(app) + "\n" + block.replace("/usr/bin/", str(d) + "/")
          + env_part.replace('"$PY" -m venv "$APP/.venv"', 'mkdir -p "$APP/.venv/bin" && ln -s "$PY" "$APP/.venv/bin/python"') + "readlink $APP/.venv/bin/python\n")
r = subprocess.run(["sh", "-c", script], capture_output=True, text=True)
check("making it again" in r.stdout and r.stdout.strip().endswith("python3.11"), f"a too old environment is made again with python3.11: {r.stdout!r}")

sc = Path("packaging/files/usr/sbin/adminpanel-selfcheck").read_text()
check('/opt/adminpanel/.venv/bin/python -c "import distrologo' in sc, "the logo check uses the panel's own Python")
check("It is in EPEL: sudo dnf install epel-release" in sc, "AlmaLinux and Rocky Linux get systemd-networkd from EPEL")
check("(semanage: $why)" in Path("packaging/files/usr/sbin/adminpanel-setup").read_text(), "setup says why semanage failed")
# 7.9.4: the logo, and the port check straight after setup restarts the panel
rec = re.search(r'^RECOMMENDS="([^"]*)"', Path("packaging/rpm/build-rpm.sh").read_text(), re.M)[1]
check(all(x in rec for x in ("(fedora-logos if fedora-release-common)", "(almalinux-logos if almalinux-release)", "(rocky-logos if rocky-release)"))
      and "system-logos" not in rec, "the .rpm recommends each system's own logo package by name (7.9.5)")
check("fedora) echo fedora-logos ;; almalinux) echo almalinux-logos ;; rocky) echo rocky-logos" in sc, "the self-check names it")
loop = sc[sc.index("# 7.9.4: setup restarts the panel"):sc.index('if [ -z "$listen" ]; then bad "nothing is listening')]
check("sleep 1" in loop and "break" in loop and "is-active" in loop, "the port check waits for the panel to listen again")
print(f"\n{len(fails)} failed" if fails else "\nall passed")
sys.exit(1 if fails else 0)
