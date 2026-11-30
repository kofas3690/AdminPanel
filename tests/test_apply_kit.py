"""Apply a kit in one command (6.60.2): tools/apply-kit.sh checks the sha256, what the archive holds and the repo's
version before anything changes, unpacks into a folder of its own and runs the kit's apply script. Runs on throw-away
repositories with kits made the same way as real ones (git format-patch, apply and finish scripts)."""
import hashlib, io, os, shutil, subprocess, sys, tarfile, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
fails = []
def check(c, m):
    if not c:
        fails.append(m); print("FAIL", m)

tmp = Path(tempfile.mkdtemp())
ENV = {**os.environ, "HOME": str(tmp / "home"), "XDG_CACHE_HOME": str(tmp / "cache"), "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
       "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid"}
(tmp / "home").mkdir()
def git(*a, cwd):
    return subprocess.run(["git", *a], cwd=cwd, env=ENV, capture_output=True, text=True)
r = tmp / "repo"; r.mkdir()
git("init", "-q", "-b", "main", cwd=r)
(r / "tools").mkdir(); (r / "packaging").mkdir(); (r / "docs").mkdir()
shutil.copy(ROOT / "tools/apply-kit.sh", r / "tools/apply-kit.sh")
(r / "tools/release.sh").write_text('#!/bin/bash\necho "release.sh ran at $(cat packaging/VERSION)" >> "$HOME/released"\n')
(r / "packaging/VERSION").write_text("1.0.0\n")
(r / "packaging/build.sh").write_text('#!/bin/bash\necho "Built: dist/adminpanel_$(cat packaging/VERSION)_all.deb"\n')
(r / "RELEASE_NOTES.md").write_text("# Notes\n\n## v1.0.0: first\n\nx\n")
(r / "app.txt").write_text("one\n")
(r / "docs/.keep").write_text("")
git("add", "-A", cwd=r); git("commit", "-qm", "start", cwd=r)
u = tmp / "upstream"                                   # where the kits are made, one after another, like the real repo
git("clone", "-q", str(r), str(u), cwd=tmp); git("checkout", "-q", "-B", "main", cwd=u)

def make_kit(v, pv, change, name=None, extra=None, patch_ok=True, advance=True):
    """A kit like the real ones: the patch is made in a copy, the scripts check the version and add the notes."""
    w = tmp / f"work{v}"
    shutil.rmtree(w, ignore_errors=True)
    git("clone", "-q", str(u), str(w), cwd=tmp)
    git("checkout", "-q", "-B", "main", cwd=w)
    assert (w / "packaging/VERSION").read_text().strip() == pv, (v, pv)
    (w / "app.txt").write_text(change); (w / "packaging/VERSION").write_text(v + "\n")
    (w / f"docs/release-v{v}.md").write_text(f"notes {v}\n")
    git("add", "-A", cwd=w); git("commit", "-qm", f"Change for {v}", cwd=w)
    pdir = tmp / f"p{v}"; shutil.rmtree(pdir, ignore_errors=True)
    git("format-patch", "-1", "--no-signature", "-o", str(pdir), cwd=w)
    patch = next(pdir.iterdir())
    if advance:
        git("pull", "-q", "--ff-only", str(w), "main", cwd=u)
    if not patch_ok:
        patch.write_text(patch.read_text().replace("-" + (r / "app.txt").read_text().splitlines()[0], "-nothing like this"))
    d = f"adminpanel-{v}-only"
    apply = f"""#!/usr/bin/env bash
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
HERE="$(cd "$(dirname "${{BASH_SOURCE[0]}}")" && pwd)"
[ -z "$(git status --porcelain)" ] || {{ echo "Uncommitted changes."; exit 1; }}
cur="$(tr -d '[:space:]' < packaging/VERSION)"
[ "$cur" = "{pv}" ] || {{ echo "needs {pv}"; exit 1; }}
git am "$HERE/{patch.name}"
bash "$HERE/finish-{v}.sh"
git commit -qam "Docs for {v}"
bash packaging/build.sh </dev/null
echo "Repo is now at {v}."
"""
    finish = f"""#!/bin/bash
set -e
python3 - <<'PY'
s = open("RELEASE_NOTES.md").read()
i = s.index("## v{pv}")
open("RELEASE_NOTES.md", "w").write(s[:i] + "## v{v}: kit\\n\\n" + open("docs/release-v{v}.md").read() + "\\n---\\n\\n" + s[i:])
PY
"""
    out = tmp / (name or f"{d}.tar.gz")
    with tarfile.open(out, "w:gz") as t:
        def add(n, data, mode=0o644):
            info = tarfile.TarInfo(n); info.size = len(data); info.mode = mode; t.addfile(info, io.BytesIO(data))
        dinfo = tarfile.TarInfo(d); dinfo.type = tarfile.DIRTYPE; dinfo.mode = 0o755; t.addfile(dinfo)
        add(f"{d}/{patch.name}", patch.read_bytes()); add(f"{d}/apply-{v}.sh", apply.encode(), 0o755); add(f"{d}/finish-{v}.sh", finish.encode(), 0o755)
        if extra:
            extra(t, d)
    return out, hashlib.sha256(out.read_bytes()).hexdigest()

def run(*a):
    p = subprocess.run(["bash", "tools/apply-kit.sh", *map(str, a)], cwd=r, env=ENV, capture_output=True, text=True, timeout=120)
    return p.returncode, p.stdout + p.stderr
def ver():
    return (r / "packaging/VERSION").read_text().strip()
def head():
    return git("rev-parse", "HEAD", cwd=r).stdout.strip()

def evil(kind):
    def f(t, d):
        if kind == "dotdot":
            i = tarfile.TarInfo(f"{d}/../../evil.sh"); i.size = 1; t.addfile(i, io.BytesIO(b"x"))
        elif kind == "abs":
            i = tarfile.TarInfo("/tmp/evil.sh"); i.size = 1; t.addfile(i, io.BytesIO(b"x"))
        elif kind == "link":
            i = tarfile.TarInfo(f"{d}/link"); i.type = tarfile.SYMTYPE; i.linkname = "/etc/passwd"; t.addfile(i)
        elif kind == "outside":
            i = tarfile.TarInfo("other/file"); i.size = 1; t.addfile(i, io.BytesIO(b"x"))
    return f
EVIL = {}
for kind in ("dotdot", "abs", "link", "outside"):
    ek, es = make_kit("1.0.1", "1.0.0", "two\n", extra=evil(kind), advance=False)
    keep = tmp / f"evil-{kind}"; keep.mkdir(); shutil.move(ek, keep / ek.name)
    EVIL[kind] = (keep / ek.name, es)
k1, s1 = make_kit("1.0.1", "1.0.0", "two\n")
k2, s2 = make_kit("1.0.2", "1.0.1", "three\n")
h0 = head()
rc, out = run(k1, "0" * 64)
check(rc != 0 and "not the kit that was sent" in out and head() == h0 and ver() == "1.0.0", f"a wrong sha256: refused, nothing changed: {out[-300:]}")
rc, out = run(k1, "abc")
check(rc != 0 and "is not a sha256" in out, "not a sha256")
rc, out = run(k1)
check(rc == 2 and "Give each kit with its sha256" in out, "a kit without its sha256")
bad = tmp / "kit.tar.gz"; shutil.copy(k1, bad)
rc, out = run(bad, s1)
check(rc != 0 and "not named like" in out, "a name that is not adminpanel-X-only.tar.gz")
rc, out = run(k2, s2)
check(rc != 0 and "needs the repo at 1.0.1, but it is at 1.0.0" in out and "Apply the kits in between first" in out and head() == h0, f"the wrong order: refused before anything: {out[-300:]}")

for kind, words in (("dotdot", "leaves its folder"), ("abs", "leaves its folder"), ("link", "not a plain file or folder"), ("outside", "outside adminpanel-1.0.1-only/")):
    rc, out = run(*EVIL[kind])
    check(rc != 0 and words in out and head() == h0 and not (tmp / "evil.sh").exists() and not Path("/tmp/evil.sh").exists(), f"an archive with a {kind} entry is refused before unpacking: {out[-200:]}")

(r / "app.txt").write_text("dirty\n")
rc, out = run(k1, s1)
check(rc != 0 and "not committed" in out, "uncommitted changes: refused")
git("checkout", "-q", "--", "app.txt", cwd=r)

rc, out = run(k1, s1, k2, s2)
check(rc == 0 and ver() == "1.0.2" and "Applied 1.0.1." in out and "Applied 1.0.2." in out and "Release it when ready" in out, f"two kits, oldest first: {out[-400:]}")
log = git("log", "--format=%s", cwd=r).stdout.splitlines()
check(log[:4] == ["Docs for 1.0.2", "Change for 1.0.2", "Docs for 1.0.1", "Change for 1.0.1"], f"the commits: {log[:4]}")
check((tmp / "cache/adminpanel-kits").is_dir() and any(p.name.startswith("1.0.1-") for p in (tmp / "cache/adminpanel-kits").iterdir()), "unpacked into a folder of its own")
h2 = head()
rc, out = run(k1, s1, k2, s2)
check(rc == 0 and "1.0.1 is already applied (the repo is at 1.0.2); passed over" in out and "1.0.2 is already applied" in out and head() == h2,
      f"run again: both are passed over, nothing changes: {out[-300:]}")

# a patch that does not apply: the message says how to put the repo back
k3, s3 = make_kit("1.0.3", "1.0.2", "four\n", patch_ok=False, advance=False)
rc, out = run(k3, s3)
check(rc != 0 and "git am --abort" in out and ver() == "1.0.2", f"a patch that does not apply: stop, with git am --abort: {out[-300:]}")
rc, out = run(k3, s3)
check(rc != 0 and "still in progress" in out, "and it is not tried again until the repo is put back")
git("am", "--abort", cwd=r)

# --release runs tools/release.sh after each kit
k3, s3 = make_kit("1.0.3", "1.0.2", "four\n")
k4, s4 = make_kit("1.0.4", "1.0.3", "five\n")
rc, out = run("--release", k3, s3, k4, s4)
rel = (tmp / "home/released").read_text() if (tmp / "home/released").exists() else ""
check(rc == 0 and rel == "release.sh ran at 1.0.3\nrelease.sh ran at 1.0.4\n", f"--release: after each kit: {rel!r} {out[-200:]}")
# 6.63.1: run again with --release after the release stopped: the newest, already applied, is released (release.sh
# itself says when it is done already); older ones are not
rc, out = run("--release", k3, s3, k4, s4)
rel = (tmp / "home/released").read_text()
check(rc == 0 and rel.endswith("release.sh ran at 1.0.4\nrelease.sh ran at 1.0.4\n") and rel.count("1.0.3") == 1, f"--release again: only the newest is released: {rel!r}")

src = (ROOT / "tools/apply-kit.sh").read_text()
check(os.access(ROOT / "tools/apply-kit.sh", os.X_OK), "tools/apply-kit.sh can be run directly")
check("push" not in src.replace("pushes", "") and "git tag" not in src, "it never pushes or tags itself")
shutil.rmtree(tmp, ignore_errors=True)
print("\n".join(fails) if fails else "apply-kit ok")
sys.exit(1 if fails else 0)
