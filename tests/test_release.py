"""One-command release (6.58.1): tools/release.sh runs the release check, tag, push, GitHub release and APT publish in
order, stops at the first failure, and on a second run passes over what is done. Runs in throw-away repositories with a
stand-in gh, release check and apt-publish; nothing real is tagged, pushed or released."""
import os, shutil, subprocess, sys, tempfile, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if not shutil.which("dpkg-deb"):
    print("skipped: dpkg-deb is not installed here"); sys.exit(77)
fails = []
def check(c, m):
    if not c:
        fails.append(m); print("FAIL", m)

tmp = Path(tempfile.mkdtemp())
G = ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid"]
def git(*a, cwd=None):
    return subprocess.run([*G, *a], cwd=cwd, capture_output=True, text=True)
bare = tmp / "remote.git"
git("init", "-q", "--bare", "-b", "main", str(bare))
r = tmp / "repo"
git("clone", "-q", str(bare), str(r))
git("checkout", "-q", "-B", "main", cwd=r)
(r / "tools").mkdir(); (r / "packaging").mkdir(); (r / "docs").mkdir()
shutil.copy(ROOT / "tools/release.sh", r / "tools/release.sh")
(r / ".gitignore").write_text("dist/\nrelease-check-report.txt\n")
(r / "packaging/VERSION").write_text("7.2.0\n")
(r / "RELEASE_NOTES.md").write_text("# Notes\n\n## v7.2.0: test\n\nx\n")
(r / "docs/release-v7.2.0.md").write_text("notes\n")
log = tmp / "log"
(r / "tools/release-check.sh").write_text(f"""#!/bin/bash
echo "release check ran" >> {log}
[ -e {tmp}/FAIL_CHECK ] && {{ echo "FAIL  something"; exit 1; }}
[ -n "$SLOW_CHECK" ] && sleep 1
V=$(cat packaging/VERSION); d=$(mktemp -d); mkdir -p $d/DEBIAN dist
printf 'Package: adminpanel\\nVersion: %s\\nArchitecture: all\\nMaintainer: t <t@x.invalid>\\nDescription: t\\n' $V > $d/DEBIAN/control
dpkg-deb -b $d dist/adminpanel_${{V}}_all.deb >/dev/null; echo "0 failed"
""")
(r / "tools/apt-publish.sh").write_text(f"""#!/bin/bash
echo "apt-publish $*" >> {log}
[ -e {tmp}/FAIL_APT ] && {{ echo "REFUSED: gpg: signing failed: Timeout" >&2; exit 1; }}
exit 0
""")
git("add", "-A", cwd=r); git("commit", "-qm", "Docs for 7.2.0", cwd=r); git("push", "-q", "-u", "origin", "main", cwd=r)
fb = tmp / "bin"; fb.mkdir()
(fb / "gh").write_text(f"""#!/bin/bash
echo "gh $*" >> {log}
case "$1 $2" in
  "auth status") [ -e {tmp}/NO_AUTH ] && exit 1; exit 0;;
  "release view") [ -e {tmp}/RELEASED ] || exit 1; [ "$4" = --json ] && echo https://example.invalid/releases/tag/v7.2.0; exit 0;;
  "release create") [ -e {tmp}/FAIL_GH ] && {{ echo "HTTP 502" >&2; exit 1; }}; touch {tmp}/RELEASED; exit 0;;
esac
exit 3
""")
(fb / "gh").chmod(0o755)
apt = tmp / "apt"; (apt / ".git").mkdir(parents=True)
ENV = {**os.environ, "PATH": f"{fb}:{os.environ['PATH']}", "APT_REPO": str(apt),
       "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid"}
def run(*a):
    log.write_text("")
    p = subprocess.run(["bash", "tools/release.sh", *a], cwd=r, env=ENV, capture_output=True, text=True, timeout=120,
                       stdin=subprocess.DEVNULL, start_new_session=True)       # no terminal: the question cannot be answered
    return p.returncode, p.stdout + p.stderr, log.read_text()
def flag(n, on=True):
    p = tmp / n
    p.touch() if on else p.unlink(missing_ok=True)
def remote_tag():
    return git("ls-remote", "--tags", str(bare), "refs/tags/v7.2.0", cwd=r).stdout.strip()
def local_tag():
    return git("tag", "-l", "v7.2.0", cwd=r).stdout.strip()

flag("FAIL_CHECK")
rc, out, lg = run("--yes")
check(rc != 0 and "release check found problems" in out and not local_tag() and not remote_tag(), f"a failed release check stops before tagging: {out[-300:]}")
flag("FAIL_CHECK", False)

rc, out, lg = run()
check(rc != 0 and 'not released: the answer was ""' in out and not local_tag() and "gh release create" not in lg, f"without yes nothing is tagged: {out[-300:]}")

# 6.63.1: keys pressed while the check runs (an arrow key) must not spoil the answer; typed in a real terminal
import pty, select
def run_tty(keys_during, answer, extra=()):
    log.write_text("")
    pid, fd = pty.fork()
    if pid == 0:
        os.chdir(r); os.execvpe("bash", ["bash", "tools/release.sh", *extra], {**ENV, "SLOW_CHECK": "1"})
    out, sent, t = b"", False, time.time()
    os.write(fd, keys_during)                      # while the release check runs
    while time.time() - t < 60:
        rr, _, _ = select.select([fd], [], [], 0.2)
        if rr:
            try:
                d = os.read(fd, 4096)
            except OSError:
                break
            if not d:
                break
            out += d
        if not sent and b"Type yes to go on:" in out:
            time.sleep(0.2); os.write(fd, answer); sent = True
    os.waitpid(pid, 0)
    return out.decode(errors="replace"), log.read_text()
out, lg = run_tty(b"\x1b[B\x1b[B\r", b"\x1b[Byes\r", ("--no-apt",))
check("gh release create" in lg or "Tagged v7.2.0" in out, f"arrow keys before and inside the answer are ignored: yes is yes: {out[-400:]}")
check("not released" not in out, "and it is not refused")
git("tag", "-d", "v7.2.0", cwd=r); git("push", "-q", str(bare), ":refs/tags/v7.2.0", cwd=r); flag("RELEASED", False)

flag("NO_AUTH")
rc, out, lg = run("--yes")
check(rc != 0 and "not signed in" in out and "release check ran" not in lg, f"gh not signed in: stopped first: {out[-200:]}")
flag("NO_AUTH", False)

flag("FAIL_GH")
rc, out, lg = run("--yes")
check(rc != 0 and "making the GitHub release failed" in out and local_tag() and remote_tag() and "apt-publish" not in lg, f"the release fails: the tag is pushed, it stops there: {out[-300:]}")
flag("FAIL_GH", False)
flag("FAIL_APT")
rc, out, lg = run("--yes")
check(rc != 0 and "already on this commit" in out and "gh release create v7.2.0 dist/adminpanel_7.2.0_all.deb" in lg and "--notes-file docs/release-v7.2.0.md" in lg
      and "apt-publish --push dist/adminpanel_7.2.0_all.deb" in lg and "APT repository failed" in out, f"run again: passes over the tag, makes the release, apt fails: {out[-400:]} {lg}")
flag("FAIL_APT", False)
rc, out, lg = run("--yes")
check(rc == 0 and "already exists; it is left as it is" in out and "gh release create" not in lg and "apt-publish --push" in lg and "Released AdminPanel 7.2.0" in out
      and "https://example.invalid/releases/tag/v7.2.0" in out, f"and again: only apt is left, then done: {out[-400:]}")
rc, out, lg = run("--yes", "--no-apt")
check(rc == 0 and "apt-publish" not in lg and ("left out" in out or "is released already" in out), "--no-apt leaves the APT step out (here: all else is done, so released already)")
shutil.rmtree(apt)
rc, out, lg = run("--yes")
check(rc == 0 and "no APT repository" in out and "apt-publish" not in lg, "no APT repository here: that step is left out, with a note")
(apt / ".git").mkdir(parents=True)
# 6.62.3: run again once everything is done (as after pasting it below a kit that did not apply): says so, changes nothing
(apt / "pool/main/a/adminpanel").mkdir(parents=True)
(apt / "pool/main/a/adminpanel/adminpanel_7.2.0_all.deb").write_text("x")
rc, out, lg = run("--yes")
check(rc == 0 and "is released already" in out and "release check ran" not in lg and "gh release create" not in lg and "apt-publish" not in lg,
      f"everything done: released already, nothing run: {out[-300:]} {lg}")
rc, out, lg = run()
check(rc == 0 and "is released already" in out and "Type yes" not in out, "and it does not even ask")
shutil.rmtree(apt / "pool")
rc, out, lg = run("--yes")
check(rc == 0 and "is released already" not in out and "apt-publish --push" in lg, "not in the APT repository yet: it goes on to publish")

# never move a tag: a new commit with the same version is refused, here and on GitHub
(r / "README.md").write_text("x\n"); git("add", "-A", cwd=r); git("commit", "-qm", "more", cwd=r)
rc, out, lg = run("--yes")
check(rc != 0 and "already exists here, on another commit" in out and "release check ran" not in lg, f"the tag is on another commit: refused: {out[-300:]}")
git("tag", "-d", "v7.2.0", cwd=r)
rc, out, lg = run("--yes")
check(rc != 0 and "GitHub already has the tag v7.2.0 on another commit" in out, f"GitHub has it on another commit: refused: {out[-300:]}")
# the other refusals
(r / "README.md").write_text("changed\n")
rc, out, lg = run("--yes")
check(rc != 0 and "not committed" in out and "README.md" in out, "changes that are not committed: refused")
git("checkout", "-q", "--", "README.md", cwd=r)
git("checkout", "-q", "-b", "other", cwd=r)
rc, out, lg = run("--yes")
check(rc != 0 and "not main" in out, "not on main: refused")
git("checkout", "-q", "main", cwd=r)
rc, out, lg = run("--bogus")
check(rc == 2 and "Unknown option" in out, "an unknown option")
src = (ROOT / "tools/release.sh").read_text()
check("Co-Authored" not in src and "push --force" not in src and "push -f" not in src and "tag -d" not in src and "release delete" not in src,
      "it never forces, deletes or replaces")
check(os.access(ROOT / "tools/release.sh", os.X_OK), "tools/release.sh can be run directly")
check("tools/release.sh" in (ROOT / "tools/release-check.sh").read_text(), "the release check mentions it")
shutil.rmtree(tmp, ignore_errors=True)
print("\n".join(fails) if fails else "release ok")
sys.exit(1 if fails else 0)
