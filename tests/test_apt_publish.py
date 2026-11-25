"""APT repository (6.49.0): tools/apt-publish.sh builds a signed repository that a real apt accepts, limited to
AdminPanel by the pin in docs/INSTALL.md, and refuses what would be unsafe to publish. Runs in throw-away folders with
a throw-away key; your own keys and ~/apt are never touched. Needs apt-ftparchive (apt-utils), gpg and dpkg-deb."""
import os, shutil, subprocess, sys, tempfile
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
check(rc == 0 and "Already published" in out, "the same file again is fine")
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

shutil.rmtree(tmp, ignore_errors=True)
print("\n".join(fails) if fails else "apt publish ok")
sys.exit(1 if fails else 0)
