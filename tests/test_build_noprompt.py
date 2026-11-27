"""The build never waits for a password (6.57.2). packaging/build.sh checked the sudo rules with `visudo`, and when that
was not on the PATH (it is in /usr/sbin, which a normal user's PATH lacks on Debian) it ran `sudo visudo`, which sat
waiting for a password while the apply script hid the output. Now it finds /usr/sbin/visudo, uses sudo only with -n,
and otherwise notes that the check was left to the release check."""
import os, shutil, subprocess, sys, tempfile, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUILD = ROOT / "packaging/build.sh"
if not shutil.which("dpkg-deb"):
    print("skipped: dpkg-deb is not installed here"); sys.exit(77)
fails = []
def check(c, m):
    if not c:
        fails.append(m); print("FAIL", m)

src = BUILD.read_text()
code = "\n".join(l for l in src.splitlines() if not l.lstrip().startswith("#"))
import re
RUN = re.compile(r"(^|[;&|(]|\bthen|\bdo|\belse|\$\()\s*sudo\s+(?!-n\b)")      # sudo run as a command, not -n
bare = [l.strip() for l in code.splitlines() if RUN.search(l)]
check(not bare, f"build.sh uses sudo only with -n (never asks for a password): {bare}")
check("/usr/sbin/visudo" in src, "build.sh looks for visudo in /usr/sbin too")
check("/usr/sbin/visudo" in (ROOT / "tools/release-check.sh").read_text(), "so does the release check")

tmp = Path(tempfile.mkdtemp())
VER = (ROOT / "packaging/VERSION").read_text().strip()
fb = tmp / "bin"; fb.mkdir()
def tool(name, body):
    (fb / name).write_text("#!/bin/bash\n" + body + "\n"); (fb / name).chmod(0o755)
# a sudo that, like the real one, waits for a password unless -n is given
tool("sudo", 'for a in "$@"; do [ "$a" = -n ] && { echo "sudo: a password is required" >&2; exit 1; }; done\nsleep 300')

def build(path, n):
    t = time.time()
    try:
        r = subprocess.run(["bash", str(BUILD), VER, str(tmp / f"out{n}")], env={**os.environ, "PATH": path}, stdin=subprocess.DEVNULL,
                           capture_output=True, text=True, timeout=150)
        return r.returncode, r.stdout + r.stderr, time.time() - t
    except subprocess.TimeoutExpired as e:
        return None, (e.stdout or b"").decode() if isinstance(e.stdout, bytes) else (e.stdout or ""), time.time() - t

plain = ":".join(p for p in os.environ["PATH"].split(":") if not p.endswith("sbin"))
# 1. a normal user's PATH without /usr/sbin (the case that hung): visudo is found in /usr/sbin
if os.path.exists("/usr/sbin/visudo"):
    rc, out, sec = build(f"{fb}:{plain}", 1)
    check(rc == 0 and "sudo rules OK" in out and (tmp / f"out1/adminpanel_{VER}_all.deb").exists(), f"/usr/sbin/visudo is used without being on the PATH: rc={rc} {out[-300:]}")
else:
    print("note: /usr/sbin/visudo is not here, so case 1 was left out")
# 2. visudo cannot run as this user: a note, no waiting
tool("visudo", 'echo "visudo: unable to open $2: Permission denied" >&2; exit 1')
rc, out, sec = build(f"{fb}:{plain}", 2)
check(rc == 0 and "could not check" in out and "release-check" in out and sec < 120, f"visudo cannot run: a note, the build goes on, no password asked: rc={rc} {sec:.0f}s {out[-300:]}")
# 3. a real mistake in a rule stops the build
tool("visudo", 'echo "$2:3:12: syntax error" >&2; echo "parse error in $2 near line 3" >&2; exit 1')
rc, out, sec = build(f"{fb}:{plain}", 3)
check(rc not in (0, None) and "invalid sudo rule" in out and "near line 3" in out, f"a mistake in a rule stops the build: rc={rc} {out[-300:]}")
# 4. sudo works without a password (cached or NOPASSWD): it is used, with -n
tool("sudo", 'echo "$*" >> "' + str(tmp / "sudo.log") + '"\n[ "$1" = -n ] || { sleep 300; exit 1; }\nshift\n[ "$1" = true ] && exit 0\nexit 0')
tool("visudo", 'echo "visudo: unable to open $2: Permission denied" >&2; exit 1')
rc, out, sec = build(f"{fb}:{plain}", 4)
log = (tmp / "sudo.log").read_text() if (tmp / "sudo.log").exists() else ""
check(rc == 0 and "sudo rules OK" in out and "-n true" in log and "-cf" in log and all(l.startswith("-n ") for l in log.splitlines()),
      f"sudo without a password is used, always with -n: rc={rc} {log!r} {out[-200:]}")

shutil.rmtree(tmp, ignore_errors=True)
print("\n".join(fails) if fails else "build never waits ok")
sys.exit(1 if fails else 0)
