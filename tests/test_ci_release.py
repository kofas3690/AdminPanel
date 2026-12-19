"""Releases from any machine (7.2.1). With throw-away keys and repositories (your own keys, ~/apt and GitHub are never
touched):
  * the workflow: only tags on main, no third-party actions, the secrets only in the approved publish job;
  * the APT key the package carries: public only, with a signing subkey (tools/check-apt-keyring.sh);
  * tools/ci-publish.sh signs with the SUBKEY only, refuses the main key's secret, and pushes the APT repository;
    servers trust that once they have the key with the subkey, and not before;
  * tools/apt-publish.sh on your own machine still signs with the MAIN key, which every server can check;
  * the .deb gives a server the subkey only when its key has the same main fingerprint;
  * tools/sync.sh: behind, ahead, gone its own way, changes, tags not pushed; --pull only fast-forwards;
  * tools/release.sh: with the workflow it stops after the push; --local does everything here as before."""
import os, re, shutil, subprocess, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
fails = []
def check(c, m):
    if not c:
        fails.append(m); print("FAIL", m)
tmp = Path(tempfile.mkdtemp())

# ---- the workflow
import yaml
wf = yaml.safe_load((ROOT / ".github/workflows/release.yml").read_text())
on = wf.get("on", wf.get(True))
check(list(on) == ["push"] and list(on["push"]) == ["tags"] and on["push"]["tags"] == ["v[0-9]+.[0-9]+.[0-9]+"], f"only version tags start it: {on}")
check(wf["permissions"] == {"contents": "read"} and wf["concurrency"]["cancel-in-progress"] is False, "read-only by default, one release at a time")
raw = (ROOT / ".github/workflows/release.yml").read_text()
check(not re.search(r"^\s*-?\s*uses:", raw, re.M), "no third-party actions")
b, p = wf["jobs"]["build"], wf["jobs"]["publish"]
check("secrets." not in yaml.safe_dump(b) and "environment" not in b, "the build job never sees a secret")
check(p["environment"] == "apt-publish" and p["needs"] == "build" and p["permissions"] == {"contents": "read"}, "publish waits for approval and can only read")
bs = " ".join(s.get("run", "") for s in b["steps"])
check("merge-base --is-ancestor HEAD origin/main" in bs and '"${GITHUB_SHA}"' in bs and "tools/ci-build.sh" in bs, "a tag on main only, the tag that started it, then the build script")
clone_scripts = [b["steps"][0]["run"], p["steps"][0]["run"]]
check(all("for attempt in 1 2 3; do" in s and "rm -rf src" in s and 'sleep "$((attempt * 5))"' in s for s in clone_scripts), "both release jobs retry failed repository clones with cleanup and backoff")
check('git config user.email "kofas3690@gmail.com"' in bs, "the build's throw-away commits are Kofi's (the runner has no git name)")
cb = (ROOT / "tools/ci-build.sh").read_text()
check("packaging/live/requirements.lock" in cb and "tools/test-requirements.txt" in cb and "httpx==" in (ROOT / "tools/test-requirements.txt").read_text(), "the build installs the lock and the pinned test tools (7.2.2)")
check(bs.count("set-url origin") == 1 and " ".join(s.get("run", "") for s in p["steps"]).count("set-url origin") == 1, "the token is not kept in the clones")
penv = p["steps"][-1]["env"]
check(set(penv) == {"APT_SIGNING_KEY", "APT_SIGNING_PASSPHRASE", "APT_DEPLOY_KEY", "APT_SIGNER", "APT_REPO_URL"} and "tools/ci-publish.sh" in p["steps"][-1]["run"], "the publish step and its secrets")

if not all(shutil.which(t) for t in ("gpg", "gpgv", "apt-ftparchive", "dpkg-deb")):
    print("NOTE: gpg, gpgv, apt-ftparchive or dpkg-deb missing: the key and publishing parts were skipped")
else:
    # ---- throw-away keys: a main key, its public part before and after a signing subkey
    gh = tmp / "gnupg"; gh.mkdir(mode=0o700)
    GE = {**os.environ, "GNUPGHOME": str(gh)}
    def gpg(*a, env=GE, inp=None):
        return subprocess.run(["gpg", "--batch", *a], env=env, capture_output=True, input=inp)
    gpg("--passphrase", "pw", "--pinentry-mode", "loopback", "--quick-gen-key", "Test APT <test-apt@example.invalid>", "ed25519", "sign", "1y")
    FPR = re.search(rb"^fpr:+([0-9A-F]{40}):", gpg("--with-colons", "--list-keys").stdout, re.M).group(1).decode()
    old_pub = gpg("--export", FPR).stdout
    gpg("--passphrase", "pw", "--pinentry-mode", "loopback", "--quick-add-key", FPR, "ed25519", "sign", "1y")
    cols = gpg("--with-colons", "--list-keys", FPR).stdout.decode()
    SUB = re.findall(r"^fpr:+([0-9A-F]{40}):", cols, re.M)[-1]
    check(SUB != FPR, "a subkey was made")
    new_pub = gpg("--export", FPR).stdout
    sub_secret = gpg("--armor", "--passphrase", "pw", "--pinentry-mode", "loopback", "--export-secret-subkeys", SUB + "!").stdout.decode()
    main_secret = gpg("--armor", "--passphrase", "pw", "--pinentry-mode", "loopback", "--export-secret-keys", FPR).stdout.decode()
    for n, data in (("old.gpg", old_pub), ("new.gpg", new_pub), ("secret.asc", main_secret.encode()), ("junk.gpg", b"not a key")):
        (tmp / n).write_bytes(data)

    def ckr(f):
        r = subprocess.run(["bash", str(ROOT / "tools/check-apt-keyring.sh"), str(f)], capture_output=True, text=True)
        return r.returncode, r.stdout
    rc, out = ckr(tmp / "new.gpg"); check(rc == 0 and f"OK primary {FPR}" in out and f"OK signing subkey {SUB}" in out, f"public key with a subkey: {out}")
    rc, out = ckr(tmp / "old.gpg"); check(rc == 1 and "no signing subkey" in out, f"no subkey: {out}")
    rc, out = ckr(tmp / "secret.asc"); check(rc == 1 and "SECRET" in out, f"a secret key is never shipped: {out}")
    rc, out = ckr(tmp / "junk.gpg"); check(rc == 1, "not a key")
    rc, out = ckr(tmp / "missing.gpg"); check(rc == 1 and "missing" in out, "missing")

    # ---- a source copy with a released .deb, and a bare APT repository
    def mkdeb(path, v):
        d = tmp / f"deb-{v}"; (d / "DEBIAN").mkdir(parents=True)
        (d / "DEBIAN/control").write_text(f"Package: adminpanel\nVersion: {v}\nArchitecture: all\nMaintainer: t <t@x.invalid>\nDescription: t\n")
        path.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["dpkg-deb", "--root-owner-group", "-b", str(d), str(path)], check=True, capture_output=True)
    src = tmp / "src"; (src / "tools").mkdir(parents=True); (src / "packaging").mkdir()
    for t in ("ci-publish.sh", "apt-publish.sh"):
        shutil.copy(ROOT / "tools" / t, src / "tools" / t)
    (src / "packaging/VERSION").write_text("7.2.2\n"); (src / "README.md").write_text("x\n")
    mkdeb(src / "dist/adminpanel_7.2.2_all.deb", "7.2.2")
    G = ["git", "-c", "user.name=Kofi", "-c", "user.email=kofas3690@gmail.com"]
    subprocess.run([*G, "init", "-q", "-b", "main", str(src)], check=True)
    subprocess.run([*G, "-C", str(src), "add", "-A"], check=True); subprocess.run([*G, "-C", str(src), "commit", "-qm", "x"], check=True)
    aptbare = tmp / "apt.git"; subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(aptbare)], check=True)
    seed = tmp / "aptseed"; subprocess.run(["git", "clone", "-q", str(aptbare), str(seed)], capture_output=True)
    (seed / ".keep").write_text(""); subprocess.run([*G, "-C", str(seed), "add", "-A"], check=True)
    subprocess.run([*G, "-C", str(seed), "commit", "-qm", "start"], check=True); subprocess.run(["git", "-C", str(seed), "push", "-q", "origin", "HEAD:main"], check=True)

    runner_home = tmp / "runner"; runner_home.mkdir()
    def ci(secret, signer=SUB, passphrase="pw"):
        env = {k: v for k, v in os.environ.items() if not k.startswith(("GNUPG", "APT_", "GIT_"))}
        env.update(HOME=str(runner_home), APT_SIGNING_KEY=secret, APT_SIGNING_PASSPHRASE=passphrase, APT_DEPLOY_KEY="unused for a local repository",
                   APT_SIGNER=signer, APT_REPO_URL=str(aptbare), APT_URL="http://127.0.0.1:9/apt", APT_WAIT="0",
                   GIT_AUTHOR_NAME="Kofi", GIT_AUTHOR_EMAIL="kofas3690@gmail.com", GIT_COMMITTER_NAME="Kofi", GIT_COMMITTER_EMAIL="kofas3690@gmail.com")
        r = subprocess.run(["bash", "tools/ci-publish.sh"], cwd=src, env=env, capture_output=True, text=True, timeout=180)
        return r.returncode, r.stdout + r.stderr

    rc, out = ci(main_secret)
    check(rc != 0 and "MAIN key's secret part" in out, f"the main key's secret is refused: {out[-300:]}")
    rc, out = ci(sub_secret, passphrase="wrong")
    check(rc != 0 and "could not sign" in out, f"a wrong passphrase changes nothing: {out[-300:]}")
    check(not subprocess.run(["git", "-C", str(aptbare), "log", "--oneline", "main"], capture_output=True, text=True).stdout.count("AdminPanel"), "nothing pushed")
    rc, out = ci(sub_secret)
    check(rc == 0 and "Pushed: AdminPanel 7.2.2" in out and "signed with its subkey" in out, f"published with the subkey: {out[-500:]}")
    pub = tmp / "pub"; subprocess.run(["git", "clone", "-q", str(aptbare), str(pub)], check=True)
    log = subprocess.run(["git", "-C", str(pub), "log", "-1", "--format=%an <%ae>"], capture_output=True, text=True).stdout.strip()
    check(log == "Kofi <kofas3690@gmail.com>", f"the APT repository's commit is Kofi's: {log}")
    inrel = pub / "dists/stable/InRelease"
    def gpgv(keyring, f):
        return subprocess.run(["gpgv", "--status-fd", "1", "--keyring", str(keyring), str(f)], capture_output=True, text=True)
    v_new, v_old = gpgv(tmp / "new.gpg", inrel), gpgv(tmp / "old.gpg", inrel)
    check(v_new.returncode == 0 and f"VALIDSIG {SUB}" in v_new.stdout, f"signed by the subkey, trusted by the key with the subkey: {v_new.stdout}")
    check(v_old.returncode != 0, "a server with the old key cannot check it (why 7.2.1 gives servers the subkey first)")
    check("PRIVATE" not in (pub / "key.asc").read_text() and (pub / "fingerprint.txt").read_text().strip() == FPR, "the published key is public, the fingerprint the main key's")
    gone = [p for p in Path(tempfile.gettempdir()).glob("tmp*/deploy")]
    check(not gone, "no deploy key file left behind")

    # ---- on your own machine: the main key signs, as before, even now that a subkey exists
    aptlocal = tmp / "aptlocal"; subprocess.run(["git", "init", "-q", str(aptlocal)], check=True)
    mkdeb(tmp / "local/adminpanel_7.2.1_all.deb", "7.2.1")
    pf = tmp / "pass"; pf.write_text("pw")
    env = {**GE, "APT_KEY": FPR, "APT_PASSPHRASE_FILE": str(pf)}
    r = subprocess.run(["bash", str(ROOT / "tools/apt-publish.sh"), "--repo", str(aptlocal), str(tmp / "local/adminpanel_7.2.1_all.deb")], env=env, capture_output=True, text=True, timeout=120)
    check(r.returncode == 0, "local publish: " + (r.stdout + r.stderr)[-300:])
    v = gpgv(tmp / "old.gpg", aptlocal / "dists/stable/InRelease")
    check(v.returncode == 0 and f"VALIDSIG {FPR}" in v.stdout, f"the main key signs on your machine, so every server can check it: {v.stdout}")
    r = subprocess.run(["bash", str(ROOT / "tools/apt-publish.sh"), "--repo", str(aptlocal), "--check"], env={**env, "APT_SIGNER": "ABC"}, capture_output=True, text=True)
    check(r.returncode != 0 and "full fingerprint" in r.stderr, "APT_SIGNER must be a fingerprint")
    r = subprocess.run(["bash", str(ROOT / "tools/apt-publish.sh"), "--repo", str(aptlocal), "--check"], env={**env, "APT_SIGNER": "0" * 40}, capture_output=True, text=True)
    check(r.returncode != 0 and "not a subkey" in r.stderr, "APT_SIGNER must be a subkey of this key")

    # ---- the .deb: a server's APT key gets the subkey only from a key with the same main fingerprint
    pi = (ROOT / "packaging/debian/postinst").read_text()
    block = pi[pi.index("    # 4c."):pi.index("    # 5. services")].replace("-o root -g root ", "")
    def refresh(existing, shipped):
        kr, share = tmp / "keyrings/adminpanel.gpg", tmp / "share"
        shutil.rmtree(tmp / "keyrings", ignore_errors=True); shutil.rmtree(share, ignore_errors=True)
        share.mkdir(); (tmp / "keyrings").mkdir()
        if existing is not None:
            kr.write_bytes(existing)
        if shipped is not None:
            (share / "apt-keyring.gpg").write_bytes(shipped)
        script = f'SHARE={share}\n' + block.replace("/usr/share/keyrings/adminpanel.gpg", str(kr))
        r = subprocess.run(["sh", "-c", script], capture_output=True, text=True)
        return (kr.read_bytes() if kr.exists() else None), r.stdout + r.stderr
    got, out = refresh(old_pub, new_pub); check(got == new_pub and "signing subkey" in out, f"same main key: the subkey is added: {out}")
    other = tempfile.mkdtemp(); oe = {**os.environ, "GNUPGHOME": other}
    subprocess.run(["gpg", "--batch", "--passphrase", "", "--quick-gen-key", "Other <o@example.invalid>", "ed25519", "sign", "1y"], env=oe, capture_output=True)
    other_pub = subprocess.run(["gpg", "--batch", "--export"], env=oe, capture_output=True).stdout
    got, out = refresh(old_pub, other_pub); check(got == old_pub and "left as it is" in out, f"another key never replaces yours: {out}")
    got, out = refresh(None, new_pub); check(got is None, "a server without the APT repository gets no key file")
    got, out = refresh(old_pub, None); check(got == old_pub, "a package without the key file changes nothing")
    check("# 4c. the APT repository's key (7.2.1)" in (ROOT / "packaging/rpm/post.sh").read_text(), "the .rpm's script keeps the step list")

# ---- tools/sync.sh
G = ["git", "-c", "user.name=Kofi", "-c", "user.email=kofas3690@gmail.com"]
def git(*a, cwd):
    return subprocess.run([*G, *a], cwd=cwd, capture_output=True, text=True)
origin = tmp / "origin.git"; git("init", "-q", "--bare", "-b", "main", str(origin), cwd=tmp)
a = tmp / "machineA"; git("clone", "-q", str(origin), str(a), cwd=tmp)
(a / "tools").mkdir(); (a / "packaging").mkdir()
shutil.copy(ROOT / "tools/sync.sh", a / "tools/sync.sh"); (a / "packaging/VERSION").write_text("7.2.0\n")
git("add", "-A", cwd=a); git("commit", "-qm", "Docs for 7.2.0", cwd=a); git("push", "-q", "-u", "origin", "HEAD:main", cwd=a)
git("tag", "-a", "v7.2.0", "-m", "x", cwd=a); git("push", "-q", "origin", "v7.2.0", cwd=a)
bm = tmp / "machineB"; git("clone", "-q", str(origin), str(bm), cwd=tmp)
SE = {**os.environ, "HOME": str(tmp / "home"), "APT_REPO": str(tmp / "noapt")}
def sync(where, *a):
    r = subprocess.run(["bash", "tools/sync.sh", *a], cwd=where, env=SE, capture_output=True, text=True, timeout=60)
    return r.returncode, r.stdout + r.stderr
rc, out = sync(bm); check(rc == 0 and "UP TO DATE" in out and "newest release tag v7.2.0" in out, f"up to date: {out}")
(a / "packaging/VERSION").write_text("7.2.1\n"); git("commit", "-qam", "Docs for 7.2.1", cwd=a); git("push", "-q", "origin", "HEAD:main", cwd=a)
rc, out = sync(bm); check(rc == 1 and "BEHIND: GitHub has 1 commit(s)" in out and (bm / "packaging/VERSION").read_text().strip() == "7.2.0", f"behind, nothing changed: {out}")
rc, out = sync(bm, "--pull"); check(rc == 0 and "UPDATED" in out and (bm / "packaging/VERSION").read_text().strip() == "7.2.1", f"pulled: {out}")
(bm / "packaging/VERSION").write_text("7.2.2\n")
rc, out = sync(bm, "--pull"); check(rc == 1 and "CHANGES not committed" in out, f"changes: {out}")
git("commit", "-qam", "Docs for 7.2.2", cwd=bm)
rc, out = sync(bm); check(rc == 1 and "AHEAD: 1 commit(s)" in out and "Do not apply the same kit on another machine" in out, f"ahead: {out}")
git("tag", "-a", "v7.2.2", "-m", "x", cwd=bm)
rc, out = sync(bm); check("TAG NOT PUSHED: v7.2.2" in out, f"a tag not pushed: {out}")
(a / "packaging/VERSION").write_text("7.2.2\n"); git("commit", "-qam", "Docs for 7.2.2 (other machine)", cwd=a); git("push", "-q", "origin", "HEAD:main", cwd=a)
before = git("rev-parse", "HEAD", cwd=bm).stdout
rc, out = sync(bm, "--pull"); check(rc == 1 and "WENT ITS OWN WAY" in out and git("rev-parse", "HEAD", cwd=bm).stdout == before, f"diverged: nothing changed: {out}")
check("git push" not in (ROOT / "tools/sync.sh").read_text().replace("# It never pushes", ""), "sync.sh never pushes")

# ---- tools/release.sh with the workflow: tag and push here, GitHub does the rest
r = tmp / "rel"; rb = tmp / "rel.git"
git("init", "-q", "--bare", "-b", "main", str(rb), cwd=tmp); git("clone", "-q", str(rb), str(r), cwd=tmp)
for d in ("tools", "packaging", "docs", ".github/workflows"):
    (r / d).mkdir(parents=True, exist_ok=True)
shutil.copy(ROOT / "tools/release.sh", r / "tools/release.sh"); shutil.copy(ROOT / ".github/workflows/release.yml", r / ".github/workflows/release.yml")
(r / ".gitignore").write_text("dist/\n"); (r / "packaging/VERSION").write_text("7.2.2\n")
(r / "RELEASE_NOTES.md").write_text("## v7.2.2: t\n"); (r / "docs/release-v7.2.2.md").write_text("n\n")
lg = tmp / "rlog"
(r / "tools/release-check.sh").write_text(f"""#!/bin/bash
echo check >> {lg}; V=$(cat packaging/VERSION); d=$(mktemp -d); mkdir -p $d/DEBIAN dist
printf 'Package: adminpanel\\nVersion: %s\\nArchitecture: all\\nMaintainer: t <t@x.invalid>\\nDescription: t\\n' $V > $d/DEBIAN/control
dpkg-deb -b $d dist/adminpanel_${{V}}_all.deb >/dev/null
""")
(r / "tools/apt-publish.sh").write_text(f"#!/bin/bash\necho apt-publish >> {lg}\n")
git("add", "-A", cwd=r); git("commit", "-qm", "Docs for 7.2.2", cwd=r); git("push", "-q", "-u", "origin", "main", cwd=r)
fb = tmp / "fakebin"; fb.mkdir()
(fb / "gh").write_text(f"""#!/bin/bash
echo "gh $*" >> {lg}
case "$1 $2" in "auth status") exit 0;; "release view") [ -e {tmp}/REL ] || exit 1; exit 0;; "release create") touch {tmp}/REL; exit 0;; esac
exit 0
""")
(fb / "gh").chmod(0o755)
(tmp / "rapt" / ".git").mkdir(parents=True)
RE = {**os.environ, "PATH": f"{fb}:{os.environ['PATH']}", "APT_REPO": str(tmp / "rapt"), "GIT_AUTHOR_NAME": "Kofi", "GIT_AUTHOR_EMAIL": "kofas3690@gmail.com",
      "GIT_COMMITTER_NAME": "Kofi", "GIT_COMMITTER_EMAIL": "kofas3690@gmail.com"}
if shutil.which("dpkg-deb"):
    lg.write_text("")
    p_ = subprocess.run(["bash", "tools/release.sh", "--yes"], cwd=r, env=RE, capture_output=True, text=True, timeout=120, stdin=subprocess.DEVNULL)
    out, l = p_.stdout + p_.stderr, lg.read_text()
    tagged = git("ls-remote", "--tags", str(rb), "refs/tags/v7.2.2", cwd=r).stdout.strip()
    check(p_.returncode == 0 and tagged and "on GitHub" in out and "approve" in out, f"with the workflow: tagged and pushed, GitHub takes over: {out[-400:]}")
    check("release create" not in l and "apt-publish" not in l, f"nothing released or published here: {l}")
    (r / "packaging/VERSION").write_text("7.2.3\n"); (r / "RELEASE_NOTES.md").write_text("## v7.2.3: t\n"); (r / "docs/release-v7.2.3.md").write_text("n\n")
    git("commit", "-qam", "Docs for 7.2.3", cwd=r); git("push", "-q", "origin", "main", cwd=r)
    lg.write_text("")
    p_ = subprocess.run(["bash", "tools/release.sh", "--yes", "--local"], cwd=r, env=RE, capture_output=True, text=True, timeout=120, stdin=subprocess.DEVNULL)
    l = lg.read_text()
    check(p_.returncode == 0 and "release create" in l and "apt-publish" in l, f"--local: released and published here, as before: {(p_.stdout + p_.stderr)[-300:]} {l}")
print("OK" if not fails else f"{len(fails)} failed")
sys.exit(1 if fails else 0)
