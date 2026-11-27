"""APT repository (6.49.0): tools/apt-publish.sh builds a signed repository that a real apt accepts, limited to
AdminPanel by the pin in docs/INSTALL.md, and refuses what would be unsafe to publish. Runs in throw-away folders with
a throw-away key; your own keys and ~/apt are never touched. Needs apt-ftparchive (apt-utils), gpg and dpkg-deb."""
import os, shutil, subprocess, sys, tempfile, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOL = ROOT / "tools/apt-publish.sh"
missing = [t for t in ("apt-ftparchive", "gpg", "dpkg-deb") if not shutil.which(t)]
if missing:
    print(f"skipped: {', '.join(missing)} not installed here (sudo apt install apt-utils gnupg)"); sys.exit(77)

fails = []
def check(c, m):
    if not c:
        fails.append(m); print("FAIL", m)

tmp = Path(tempfile.mkdtemp())
gh = tmp / "gnupg"; gh.mkdir(mode=0o700)
env = {**os.environ, "GNUPGHOME": str(gh), "APT_KEY": "test-apt@example.invalid", "APT_VALID_DAYS": "0"}
subprocess.run(["gpg", "--batch", "--passphrase", "", "--quick-gen-key", "Test APT <test-apt@example.invalid>", "ed25519", "sign", "1y"],
               env=env, check=True, capture_output=True)
repo = tmp / "apt"; repo.mkdir()
subprocess.run(["git", "init", "-q", str(repo)], check=True)

def deb(name, version, pkg="adminpanel", arch="all", note=""):
    d = tmp / f"build-{name}"; (d / "DEBIAN").mkdir(parents=True)
    (d / "DEBIAN/control").write_text(f"Package: {pkg}\nVersion: {version}\nArchitecture: {arch}\nMaintainer: t <t@example.invalid>\nDescription: test{note}\n")
    (d / "usr/share/doc/x").mkdir(parents=True); (d / "usr/share/doc/x/README").write_text(note or "x")
    out = tmp / f"{name}.deb"
    subprocess.run(["dpkg-deb", "--root-owner-group", "-b", str(d), str(out)], check=True, capture_output=True)
    return out

def pub(*args):
    r = subprocess.run(["bash", str(TOOL), "--repo", str(repo), *map(str, args)], env=env, capture_output=True, text=True, timeout=120)
    return r.returncode, r.stdout + r.stderr

a, b = deb("a", "7.0.0"), deb("b", "7.0.1")
rc, out = pub(a, b)
check(rc == 0 and "Published: adminpanel_7.0.0_all.deb adminpanel_7.0.1_all.deb" in out, f"published two versions: {out[-400:]}")
for f in ("dists/stable/InRelease", "dists/stable/Release.gpg", "key.asc", "fingerprint.txt", ".nojekyll", "README.md",
          "dists/stable/main/binary-amd64/Packages.gz", "dists/stable/main/binary-arm64/Packages", "dists/stable/main/binary-all/Packages"):
    check((repo / f).exists(), f"{f} written")
check("PRIVATE" not in (repo / "key.asc").read_text(), "key.asc is the public key only")
rel = (repo / "dists/stable/Release").read_text()
check("Origin: AdminPanel" in rel and "Valid-Until" not in rel, "no expiry unless asked")
check(subprocess.run(["gpg", "--verify", str(repo / "dists/stable/InRelease")], env=env, capture_output=True).returncode == 0, "the index is signed")

rc, out = pub(a)
check(rc == 0 and "Already published" in out and "Nothing new to publish" in out, "the same file again is fine, and changes nothing")
before = (repo / "dists/stable/InRelease").read_bytes()
time.sleep(1.2)
pub(a)
check((repo / "dists/stable/InRelease").read_bytes() == before, "publishing the same file again leaves the signed index as it is")
rc, out = pub(deb("a2", "7.0.0", note=" changed"))
check(rc != 0 and "already published with different contents" in out, "a published version is never replaced")
rc, out = pub(deb("o", "9.9.9", pkg="openssl"))
check(rc != 0 and "Only AdminPanel" in out, "another package is refused")
rc, out = pub(deb("x", "7.0.2", arch="amd64"))
check(rc != 0 and '"all" package' in out, "another architecture is refused")
rc, out = pub(deb("v", "7.0.2~rc1"))
check(rc != 0 and "expected one like" in out, "an odd version is refused")
(repo / "oops.asc").write_text("-----BEGIN PGP PRIVATE KEY BLOCK-----\nxx\n-----END PGP PRIVATE KEY BLOCK-----\n")
rc, out = pub("--resign")
check(rc != 0 and "private key is inside the APT repository" in out and "oops.asc" in out, "a private key in the repository stops it")
(repo / "oops.asc").unlink()
rc, out = pub("--resign", "--valid-days", "30")
check(rc == 0 and "Valid-Until" in (repo / "dists/stable/Release").read_text(), "--valid-days sets an expiry")
r = subprocess.run(["bash", str(TOOL), "--repo", str(ROOT), "--resign"], env=env, capture_output=True, text=True)
check(r.returncode != 0 and "its own folder" in r.stderr, "the source folder itself is refused")

# a real apt client, with the pin from docs/INSTALL.md (origin "" is how apt names a file: repository)
if shutil.which("apt-get") and shutil.which("apt-cache"):
    c = tmp / "client"; (c / "state/lists/partial").mkdir(parents=True); (c / "cache/archives/partial").mkdir(parents=True)
    (c / "status").write_text(""); (c / "pref").mkdir()
    subprocess.run(["gpg", "--dearmor", "-o", str(c / "k.gpg"), str(repo / "key.asc")], env=env, check=True)
    (c / "sources.list").write_text(f"deb [signed-by={c}/k.gpg] file:{repo} stable main\n")
    inst = (ROOT / "docs/INSTALL.md").read_text()
    sec = inst[inst.index("### Or: install from the APT repository"): inst.index("Package: *")]
    check(sec.index("apt install -y gnupg curl") < sec.index("gpg --dearmor"), "the instructions install gpg and curl before using them")
    pin = inst[inst.index("Package: *"): inst.index("EOF", inst.index("Package: *"))].replace("kofas3690.github.io", "")
    (c / "pref/adminpanel").write_text(pin)
    A = [f"-oDir::State={c}/state", f"-oDir::State::status={c}/status", f"-oDir::Cache={c}/cache", f"-oDir::Etc::SourceList={c}/sources.list",
         "-oDir::Etc::SourceParts=/nonexistent", "-oDir::Etc::Preferences=/nonexistent", f"-oDir::Etc::PreferencesParts={c}/pref",
         "-oDebug::NoLocking=1", "-oAPT::Sandbox::User=root", "-oAPT::Architecture=amd64"]
    u = subprocess.run(["apt-get", *A, "update"], capture_output=True, text=True)
    check(u.returncode == 0 and "E:" not in u.stdout + u.stderr, f"apt accepts the repository: {u.stdout[-300:]} {u.stderr[-300:]}")
    p = subprocess.run(["apt-cache", *A, "policy", "adminpanel"], capture_output=True, text=True).stdout
    check("Candidate: 7.0.1" in p and "7.0.1 500" in p, f"apt picks the newest AdminPanel: {p}")
    ir = repo / "dists/stable/InRelease"; good = ir.read_text()
    ir.write_text(good.replace("Origin: AdminPanel", "Origin: Evil"))
    shutil.rmtree(c / "state/lists"); (c / "state/lists/partial").mkdir(parents=True)
    u = subprocess.run(["apt-get", *A, "update"], capture_output=True, text=True)
    check("BADSIG" in u.stdout + u.stderr or "not signed" in u.stdout + u.stderr, "apt refuses a changed index")
    ir.write_text(good)
else:
    print("note: apt-get not here, so the client check was left out")

# --push (6.50.0): commit, push, wait until the address serves the new index; refuse a repository with its own changes
T = ["-c", "user.name=t", "-c", "user.email=t@example.invalid"]
bare = tmp / "remote.git"
subprocess.run(["git", "init", "-q", "--bare", str(bare)], check=True)
repo2 = tmp / "apt2"
subprocess.run(["git", "clone", "-q", str(bare), str(repo2)], check=True, capture_output=True)
(repo2 / ".keep").write_text("")
subprocess.run(["git", *T, "-C", str(repo2), "add", "-A"], check=True)
subprocess.run(["git", *T, "-C", str(repo2), "commit", "-qm", "start"], check=True)
subprocess.run(["git", "-C", str(repo2), "push", "-q", "-u", "origin", "HEAD"], check=True, capture_output=True)
def push(*args, url=None, wait="5"):
    e = {**env, "APT_URL": url or f"file://{repo2}", "APT_WAIT": wait}
    r = subprocess.run(["bash", str(TOOL), "--repo", str(repo2), "--push", *map(str, args)], env=e, capture_output=True, text=True, timeout=120)
    return r.returncode, r.stdout + r.stderr
log = lambda fmt: subprocess.run(["git", "-C", str(bare), "log", "-1", f"--format={fmt}"], capture_output=True, text=True).stdout.strip()
me = subprocess.run(["git", "-C", str(ROOT), "config", "user.name"], capture_output=True, text=True).stdout.strip()

d1, d2, d3 = deb("p1", "7.1.0"), deb("p2", "7.1.1"), deb("p3", "7.1.2")
(repo2 / "stray.txt").write_text("x")
rc, out = push(d1)
check(rc != 0 and "not committed" in out and not (repo2 / "pool").exists(), f"--push refuses a repository with its own changes, before changing anything: {out[-300:]}")
(repo2 / "stray.txt").unlink()
rc, out = push(d1)
check(rc == 0 and "Pushed: AdminPanel 7.1.0" in out and "Live:" in out, f"--push publishes, pushes and sees it live: {out[-400:]}")
check(log("%s") == "AdminPanel 7.1.0" and (not me or log("%an") == me), f"the commit on the remote: {log('%an | %s')}")
check("pool/main/a/adminpanel/adminpanel_7.1.0_all.deb" in subprocess.run(["git", "-C", str(bare), "ls-tree", "-r", "--name-only", "HEAD"], capture_output=True, text=True).stdout, "the package is on the remote")
other = tmp / "other"
subprocess.run(["git", "clone", "-q", str(bare), str(other)], check=True, capture_output=True)
(other / "NOTES.txt").write_text("from elsewhere\n")
subprocess.run(["git", *T, "-C", str(other), "add", "-A"], check=True)
subprocess.run(["git", *T, "-C", str(other), "commit", "-qm", "elsewhere"], check=True)
subprocess.run(["git", "-C", str(other), "push", "-q"], check=True, capture_output=True)
rc, out = push(d2)
check(rc == 0 and (repo2 / "NOTES.txt").exists() and log("%s") == "AdminPanel 7.1.1", f"--push first takes what the remote has: {out[-300:]}")
time.sleep(1.2)     # a second later, as on a real machine: still nothing to push
rc, out = push(d2)
check(rc == 0 and "Already published" in out and "Nothing new to publish" in out and "Pushed" not in out and log("%s") == "AdminPanel 7.1.1", f"nothing new: nothing pushed: {out[-300:]}")
time.sleep(1.2)     # the index carries a date to the second: signing again in the same second gives the same bytes
rc, out = push("--resign", url=f"file://{tmp}/nowhere", wait="0")
check(rc == 0 and "Pushed: Sign the index again" in out and "does not serve the new index yet" in out, f"not live in time: a warning, the push is done: {out[-300:]}")
rc, out = push("--check")
check(rc != 0 and "cannot go with --check" in out, "--push with --check is refused")
rc, out = push(d3, wait="x")
check(rc != 0 and "--wait must be" in out, "a bad --wait is refused")
# signing safely (6.57.1): a key that cannot sign stops it before anything changes; a failure later is undone
REALGPG = shutil.which("gpg")
fb = tmp / "fakebin"; fb.mkdir()
(fb / "gpg").write_text(f"""#!/bin/bash
case " $* " in *" --clearsign "*|*" -abs "*)
    n=$(cat "$FAKE_COUNT" 2>/dev/null || echo 0); n=$((n+1)); echo $n > "$FAKE_COUNT"
    if [ "$n" -ge "$FAKE_FAIL_AT" ]; then echo "gpg: signing failed: Timeout" >&2; exit 2; fi;;
esac
exec {REALGPG} "$@"
""")
(fb / "gpg").chmod(0o755)
def status():
    return subprocess.run(["git", "-C", str(repo2), "status", "--porcelain"], capture_output=True, text=True).stdout
def tree():
    return sorted((str(p.relative_to(repo2)), p.read_bytes() if p.is_file() else b"") for p in repo2.rglob("*") if ".git" not in p.parts)
def failing(at, *args):
    cnt = tmp / f"count{at}"; cnt.unlink(missing_ok=True)
    e = {**env, "PATH": f"{fb}:{os.environ['PATH']}", "FAKE_COUNT": str(cnt), "FAKE_FAIL_AT": str(at), "APT_URL": f"file://{repo2}", "APT_WAIT": "5"}
    r = subprocess.run(["bash", str(TOOL), "--repo", str(repo2), *map(str, args)], env=e, capture_output=True, text=True, timeout=120)
    return r.returncode, r.stdout + r.stderr
before = tree(); head = log("%H")
rc, out = failing(1, "--push", d3)
check(rc != 0 and "could not sign, so nothing was changed" in out and "Added" not in out and tree() == before and status() == "" and log("%H") == head,
      f"the key cannot sign at all (a passphrase timeout): stopped before any change: {out[-400:]}")
rc, out = failing(2, "--push", d3)
check(rc != 0 and "signing the index failed" in out and "Undone:" in out and tree() == before and status() == "" and log("%H") == head,
      f"signing the index fails: the copied package and the new index are taken back: {out[-400:]}")
rc, out = failing(3, d3)
check(rc != 0 and "Undone:" in out and tree() == before and status() == "", f"the second signature fails, without --push too: undone: {out[-300:]}")
fresh = tmp / "apt3"; fresh.mkdir()
e3 = {**env, "PATH": f"{fb}:{os.environ['PATH']}", "FAKE_COUNT": str(tmp / "c3"), "FAKE_FAIL_AT": "2"}
r = subprocess.run(["bash", str(TOOL), "--repo", str(fresh), str(d3)], env=e3, capture_output=True, text=True, timeout=120)
check(r.returncode != 0 and list(fresh.iterdir()) == [], f"a first publish that fails leaves an empty folder: {[x.name for x in fresh.iterdir()]}")
rc, out = push(d3)
check(rc == 0 and "Pushed: AdminPanel 7.1.2" in out and "Checking that the key can sign" in out, f"then it publishes normally: {out[-300:]}")
# a path relative to where it is run, as in the release steps (dist/...): 6.57.1 lost it after changing folder
d4 = deb("p4", "7.1.4")
e = {**env, "APT_URL": f"file://{repo2}", "APT_WAIT": "5"}
r = subprocess.run(["bash", str(TOOL), "--repo", str(repo2), "--push", d4.name], cwd=str(d4.parent), env=e, capture_output=True, text=True, timeout=120)
check(r.returncode == 0 and "Pushed: AdminPanel 7.1.4" in r.stdout and (repo2 / "pool/main/a/adminpanel/adminpanel_7.1.4_all.deb").exists(),
      f"a relative path works: {(r.stdout + r.stderr)[-300:]}")
src = TOOL.read_text()
check(src.index("Checking that the key can sign") < src.index('install -Dm644 "$src"'), "the key is tried before anything is copied")
rel = (ROOT / "tools/release-check.sh").read_text()
check("tools/apt-publish.sh --push dist/adminpanel_${V}_all.deb" in rel, "the release check prints the one command")

shutil.rmtree(tmp, ignore_errors=True)
print("\n".join(fails) if fails else "apt publish ok")
sys.exit(1 if fails else 0)
