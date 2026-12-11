"""The dnf repository (7.8.0): tools/apt-publish.sh publishes the .rpm beside the APT repository, signed with the
signing subkey (rpmsign), indexed (createrepo_c) with a signed repomd.xml, and rpm/adminpanel.repo to download. rpm
itself checks the signature with only the public key. A second run changes nothing, another build of a published
version is refused, and a failed run leaves nothing behind. The panel then finds new versions through dnf, and a phone
may update a Fedora server. Skipped (not failed) where rpmbuild, rpmsign or createrepo_c is missing."""
import json, os, shutil, subprocess, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
d = Path(tempfile.mkdtemp()); os.environ["ADMINPANEL_DATA"] = str(d)
sys.path.insert(0, str(ROOT))
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)

src = (ROOT / "tools/apt-publish.sh").read_text()
check('*.rpm) RPMS+=("$1"); shift ;;' in src and "createrepo_c --quiet --update" in src and "repomd.xml.asc" in src, "the publisher knows .rpm files")
wf = (ROOT / ".github/workflows/release.yml").read_text()
check('-p "adminpanel-${V}-1.noarch.rpm" -D dist' in wf and "rpm createrepo-c" in wf, "the release workflow fetches the .rpm and the tools")
cp = (ROOT / "tools/ci-publish.sh").read_text()
check('bash tools/apt-publish.sh --push "$DEB" ${RPM:+"$RPM"}' in cp and "only the APT repository is published" in cp, "GitHub publishes both, or the APT one alone for a release without an .rpm")
check('${RPM:+"$RPM"}' in (ROOT / "tools/release.sh").read_text().split("4/4 APT repository")[1], "a local release publishes both when it can")

def rpm_of(version, release="1", extra=""):
    """A tiny noarch rpm named adminpanel (the real one is built by the release check)."""
    top = d / f"rb-{version}-{release}-{len(extra)}"
    for x in ("SPECS", "BUILD", "RPMS", "SOURCES", "SRPMS", "BUILDROOT"):
        (top / x).mkdir(parents=True, exist_ok=True)
    spec = top / "SPECS/a.spec"
    spec.write_text(f"""Name: adminpanel
Version: {version}
Release: {release}
Summary: test
License: MIT
BuildArch: noarch
%description
test {extra}
%install
mkdir -p %{{buildroot}}/usr/share/adminpanel-test
echo '{version} {extra}' > %{{buildroot}}/usr/share/adminpanel-test/v
%files
/usr/share/adminpanel-test/v
""")
    r = subprocess.run(["rpmbuild", "-bb", "--quiet", "--define", f"_topdir {top}", str(spec)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-500:]
    return next((top / "RPMS/noarch").glob("*.rpm"))

need = [t for t in ("rpmbuild", "rpmsign", "createrepo_c", "rpmkeys", "gpg", "apt-ftparchive", "dpkg-deb") if not shutil.which(t)]
if need:
    print("skip the publishing part: missing " + ", ".join(need))
else:
    g = d / "gnupg"; g.mkdir(mode=0o700)
    env = {**os.environ, "GNUPGHOME": str(g)}
    def gpg(*a):
        return subprocess.run(["gpg", "--batch", "--quiet", "--passphrase", "", *a], env=env, capture_output=True, text=True)
    gpg("--quick-gen-key", "Test APT <t@example.org>", "rsa2048", "sign", "1y")
    fpr = [l.split(":")[9] for l in gpg("--with-colons", "--list-keys", "t@example.org").stdout.splitlines() if l.startswith("fpr")][0]
    gpg("--quick-add-key", fpr, "rsa2048", "sign", "1y")
    sub = [l.split(":")[9] for l in gpg("--with-colons", "--list-keys", fpr).stdout.splitlines() if l.startswith("fpr")][1]
    pas = d / "pass"; pas.write_text("")
    # a tiny .deb named adminpanel too
    deb_root = d / "deb"; (deb_root / "DEBIAN").mkdir(parents=True)
    (deb_root / "DEBIAN/control").write_text("Package: adminpanel\nVersion: 7.8.0\nArchitecture: all\nMaintainer: Kofi <kofas3690@gmail.com>\nDescription: test\n")
    deb = d / "adminpanel_7.8.0_all.deb"
    subprocess.run(["dpkg-deb", "--root-owner-group", "-b", str(deb_root), str(deb)], capture_output=True, check=True)
    repo = d / "apt"; repo.mkdir()
    subprocess.run(["git", "-C", str(repo), "init", "-q"], check=True)
    penv = {**env, "APT_KEY": fpr, "APT_SIGNER": sub, "APT_PASSPHRASE_FILE": str(pas), "APT_REPO": str(repo)}
    def publish(*files):
        return subprocess.run(["bash", str(ROOT / "tools/apt-publish.sh"), *map(str, files)], env=penv, capture_output=True, text=True, timeout=180)
    r78 = rpm_of("7.8.0")
    r = publish(deb, r78)
    out = r.stdout + r.stderr
    check(r.returncode == 0 and "Added adminpanel-7.8.0-1.noarch.rpm (signed)" in out, f"published: {out[-400:]}")
    pub = repo / "rpm/adminpanel-7.8.0-1.noarch.rpm"
    db = d / "rpmdb"; db.mkdir()
    k = subprocess.run(["rpmkeys", "--dbpath", str(db), "-K", str(pub)], capture_output=True, text=True)
    check("SIGNATURES NOT OK" in k.stdout or k.returncode != 0, "without the key, rpm refuses the signature")
    subprocess.run(["rpmkeys", "--dbpath", str(db), "--import", str(repo / "key.asc")], check=True)
    k = subprocess.run(["rpmkeys", "--dbpath", str(db), "-Kv", str(pub)], capture_output=True, text=True)
    check(k.returncode == 0 and f"key ID {sub[-8:].lower()}: OK" in k.stdout, f"with the published key.asc, rpm accepts it (signed by the subkey): {k.stdout[:300]}")
    v = subprocess.run(["gpg", "--batch", "--verify", str(repo / "rpm/repodata/repomd.xml.asc"), str(repo / "rpm/repodata/repomd.xml")],
                       env={**env, "GNUPGHOME": str(g)}, capture_output=True, text=True)
    check(v.returncode == 0 and sub[-16:] in v.stderr.replace(" ", "").upper() or sub in v.stderr, "the index is signed by the subkey")
    import gzip
    prim = next((repo / "rpm/repodata").glob("*-primary.xml.gz"))
    pr = gzip.open(prim).read().decode()
    check('<name>adminpanel</name>' in pr and 'ver="7.8.0"' in pr, "the index lists AdminPanel 7.8.0")
    rf = (repo / "rpm/adminpanel.repo").read_text()
    check("[adminpanel]" in rf and "gpgcheck=1" in rf and "repo_gpgcheck=1" in rf and "includepkgs=adminpanel" in rf
          and "baseurl=https://kofas3690.github.io/apt/rpm" in rf and "gpgkey=https://kofas3690.github.io/apt/key.asc" in rf and fpr in rf, f"adminpanel.repo {rf}")
    check(not any("PRIVATE KEY" in p.read_text(errors="replace") for p in repo.rglob("*") if p.is_file() and ".git" not in p.parts), "no private key in the repository")
    subprocess.run(["git", "-C", str(repo), "add", "-A"], check=True)
    subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@x", "commit", "-qm", "one"], check=True)
    r = publish(deb, r78)
    check(r.returncode == 0 and "Already published: adminpanel-7.8.0-1.noarch.rpm (same contents)" in r.stdout and "Nothing new to publish" in r.stdout, "a second run changes nothing")
    check(subprocess.run(["git", "-C", str(repo), "status", "--porcelain"], capture_output=True, text=True).stdout == "", "and leaves the repository clean")
    other = rpm_of("7.8.0", extra="different")
    r = publish(other)
    check(r.returncode != 0 and "already published with different contents" in r.stderr, "another build of a published version is refused")
    r = publish(rpm_of("7.8.1"))
    check(r.returncode == 0 and (repo / "rpm/adminpanel-7.8.1-1.noarch.rpm").exists(), "the next version is added")
    pr = gzip.open(next((repo / "rpm/repodata").glob("*-primary.xml.gz"))).read().decode()
    check('ver="7.8.0"' in pr and 'ver="7.8.1"' in pr, "the index keeps the older version too")
    # not adminpanel: refused before anything changes
    bad_top = d / "bad"
    for x in ("SPECS", "BUILD", "RPMS", "SOURCES", "SRPMS", "BUILDROOT"):
        (bad_top / x).mkdir(parents=True, exist_ok=True)
    (bad_top / "SPECS/b.spec").write_text("Name: openssh-server\nVersion: 99.0\nRelease: 1\nSummary: x\nLicense: MIT\nBuildArch: noarch\n%description\nx\n%files\n")
    subprocess.run(["rpmbuild", "-bb", "--quiet", "--define", f"_topdir {bad_top}", str(bad_top / "SPECS/b.spec")], capture_output=True)
    badrpm = next((bad_top / "RPMS/noarch").glob("*.rpm"))
    before = sorted(p.name for p in (repo / "rpm").iterdir())
    r = publish(badrpm)
    check(r.returncode != 0 and 'is the package "openssh-server"' in r.stderr and sorted(p.name for p in (repo / "rpm").iterdir()) == before, "only AdminPanel is published")
    # a failure part-way puts everything back
    fake = d / "fakebin"; fake.mkdir()
    (fake / "createrepo_c").write_text("#!/bin/sh\nexit 1\n"); (fake / "createrepo_c").chmod(0o755)
    penv["PATH"] = f"{fake}:{os.environ['PATH']}"
    snap = {p.relative_to(repo): p.read_bytes() for p in repo.rglob("*") if p.is_file() and ".git" not in p.parts}
    r = publish(rpm_of("7.8.2"))
    after = {p.relative_to(repo): p.read_bytes() for p in repo.rglob("*") if p.is_file() and ".git" not in p.parts}
    check(r.returncode != 0 and "could not index" in r.stderr and set(after) == set(snap), f"a failed index leaves the repository as it was ({r.stderr[-200:]})")
    check(after.get(Path("rpm/repodata/repomd.xml")) == snap.get(Path("rpm/repodata/repomd.xml")), "including the old signed index")

# ---- the panel's side
import updatecheck, dnfquery, updates
yum = d / "yum.repos.d"; yum.mkdir()
updatecheck.YUM_REPOS = yum
check(updatecheck.dnf_repo_set_up() is False, "no repository: not set up")
(yum / "adminpanel.repo").write_text("[adminpanel]\nname=AdminPanel\n")
check(updatecheck.dnf_repo_set_up() is True, "the downloaded .repo: set up")
updatecheck._fedora = lambda: True
real = updatecheck.subprocess.run
updatecheck.subprocess.run = lambda a, **k: subprocess.CompletedProcess(a, 0, "7.8.0", "")
updates.query = lambda *a, timeout=180: {"candidate": "7.8.1"} if a == ("self",) else {}
i = updatecheck.apt_info()
check(i == {"ok": True, "installed": "7.8.0", "candidate": "7.8.1", "repository": True, "origins": ["adminpanel"]}, f"dnf's newest version {i}")
updatecheck.own_version = lambda: "7.8.0"
s = updatecheck.summary({"apt": i, "github": {}})
check(s["newer"] and s["latest"] == "7.8.1" and s["how"].startswith("sudo dnf upgrade --refresh adminpanel") and ".rpm" not in s["how"], f"how: {s['how']!r}")
s = updatecheck.summary({"apt": {**i, "repository": False, "candidate": ""}, "github": {"version": "7.8.1"}})
check("adminpanel-7.8.1-1.noarch.rpm" in s["how"], "without the repository: the release's .rpm, as before")
updatecheck.subprocess.run = real
dnfquery_calls = []
dnfquery._run = lambda args, timeout=180: (dnfquery_calls.append(args), subprocess.CompletedProcess(args, 0, "7.8.0\n7.8.1\n7.10.0\nnot\n", ""))[1]
check(dnfquery.own_candidate() == {"candidate": "7.10.0"}, "the newest by number, not by text")
check(["-C", "repoquery", "--repo", "adminpanel"] == dnfquery_calls[0][2:6], "asked of dnf's cache, from the AdminPanel repository only")
import mobileselfupdate
check("updatecheck.dnf_repo_set_up()" in (ROOT / "mobileselfupdate.py").read_text(), "a phone may update a Fedora server once the repository is set up")
doc = (ROOT / "docs/INSTALL.md").read_text()
check("### 2.2 Fedora" in doc and "sudo dnf install adminpanel" in doc and "https://kofas3690.github.io/apt/rpm/adminpanel.repo" in doc, "the install guide")

print(f"\n{len(fails)} failed" if fails else "\nall passed")
sys.exit(1 if fails else 0)
