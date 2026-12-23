#!/usr/bin/env bash
# Release checklist for AdminPanel. Run it inside the repo BEFORE you tag:
#
#   bash tools/release-check.sh              all checks, including building the .deb
#   bash tools/release-check.sh --no-build   everything except the build
#   bash tools/release-check.sh --selfcheck  also run `sudo adminpanel-selfcheck` (only if the package is installed here)
#
# It never changes your files, never commits, tags or pushes. It prints PASS / WARN / FAIL for each check, writes the same text
# to release-check-report.txt, and exits 1 if anything FAILED. A WARN is something to look at, not a blocker (for example a
# tool that is not installed here, so its check was skipped).
set -u
cd "$(git rev-parse --show-toplevel 2>/dev/null)" || { echo "Run this inside the AdminPanel repo."; exit 1; }
BUILD=1; SELF=0
for a in "$@"; do case "$a" in --no-build) BUILD=0;; --selfcheck) SELF=1;; *) echo "unknown option $a"; exit 1;; esac; done
REPORT=release-check-report.txt
exec > >(tee "$REPORT") 2>&1
pass=0; warns=0; fails=0
ok()  { printf 'PASS  %s\n' "$*"; pass=$((pass+1)); }
wn()  { printf 'WARN  %s\n' "$*"; warns=$((warns+1)); }
bad() { printf 'FAIL  %s\n' "$*"; fails=$((fails+1)); }
have() { command -v "$1" >/dev/null 2>&1; }
section() { printf '\n== %s ==\n' "$*"; }
# 7.2.0: logs go to a folder of this run's own: a fixed /tmp name another user made first cannot be written
TMPD="$(mktemp -d)"; trap 'rm -rf "$TMPD"' EXIT

# Use the panel's own virtualenv for the tests when there is one (it has fastapi, pyotp and so on).
PY=python3
for c in "${VIRTUAL_ENV:-/nonexistent}/bin/python" ./.venv/bin/python /opt/adminpanel/venv/bin/python "$HOME/.venv/bin/python"; do
    if [ -x "$c" ] && "$c" -c 'import fastapi, pyotp' >/dev/null 2>&1; then PY="$c"; break; fi
done
V="$(tr -d '[:space:]' < packaging/VERSION 2>/dev/null)"
echo "AdminPanel release check, version ${V:-unknown}, $(date -u +%Y-%m-%dT%H:%MZ)"

section "Git"
branch="$(git rev-parse --abbrev-ref HEAD)"
if [ "$branch" = "main" ]; then ok "on branch main"; else wn "on branch $branch, not main"; fi
dirty="$(git status --porcelain)"
if [ -z "$dirty" ]; then ok "working tree is clean"; else bad "uncommitted changes (commit or stash them first):"; echo "$dirty" | head -8 | sed 's/^/        /'; fi
# 6.62.3: a tag on this very commit is a release being finished (tools/release.sh run again after a failure), not a problem
head_c="$(git rev-parse HEAD)"
if git tag -l "v$V" | grep -q .; then
    if [ "$(git rev-parse "v$V^{commit}")" = "$head_c" ]; then ok "tag v$V is on this commit already (finishing a release)"
    else bad "tag v$V already exists locally, on another commit. A released version is never moved: make a new version"; fi
else ok "tag v$V is free locally"; fi
refs="$(git ls-remote --tags origin "refs/tags/v$V" "refs/tags/v$V^{}" 2>/dev/null || true)"
rtag="$(printf '%s\n' "$refs" | awk -v t="refs/tags/v$V^{}" '$2==t{print $1}')"
[ -n "$rtag" ] || rtag="$(printf '%s\n' "$refs" | awk -v t="refs/tags/v$V" '$2==t{print $1}')"
if [ -z "$rtag" ]; then ok "tag v$V is not on GitHub yet (or GitHub could not be reached)"
elif [ "$rtag" = "$head_c" ]; then ok "tag v$V is on GitHub at this commit already (finishing a release)"
else bad "tag v$V already exists on GitHub, on another commit"; fi
a="$(git log -1 --format='%an <%ae>')"; ae="$(git log -1 --format='%ae')"
if [ "$ae" = "kofas3690@gmail.com" ]; then ok "last commit is authored by $a"; else bad "last commit author is $a (expected the email kofas3690@gmail.com)"; fi
if git log -1 --format=%B | grep -Eiq '^(co-authored-by|claude-session)'; then bad "last commit message has a co-author or session trailer"; else ok "no co-author or session trailer on the last commit"; fi

# 7.2.1: GitHub builds and publishes the release; the package carries the APT key with its signing subkey
if [ -f .github/workflows/release.yml ]; then
    if grep -nE '^[[:space:]]*-?[[:space:]]*uses:' .github/workflows/*.yml >/dev/null 2>&1; then
        bad "a workflow uses a third-party action ($(grep -lE '^[[:space:]]*-?[[:space:]]*uses:' .github/workflows/*.yml | tr '\n' ' ')): the release workflow runs only git, gh and this repository's scripts, so nothing else sees the signing key"
    else ok "the release workflow runs no third-party actions"; fi
    kr="$(bash tools/check-apt-keyring.sh 2>&1)"
    if [ $? -eq 0 ]; then ok "the APT key the package carries is public, with a signing subkey ($(echo "$kr" | awk '/signing subkey/{print $NF}' | tail -1 | cut -c25-))"
    else bad "$(echo "$kr" | sed -n 's/^ERROR //p' | head -1)"; fi
fi

section "Version and notes"
if echo "$V" | grep -Eq '^[0-9]+\.[0-9]+\.[0-9]+$'; then ok "packaging/VERSION is $V"; else bad "packaging/VERSION is '$V', not x.y.z"; fi
head -1 RELEASE_NOTES.md >/dev/null 2>&1 || bad "RELEASE_NOTES.md is missing"
top="$(grep -m1 '^## v' RELEASE_NOTES.md 2>/dev/null | sed -E 's/^## v([0-9.]+).*/\1/')"
if [ "$top" = "$V" ]; then ok "RELEASE_NOTES.md starts with v$V"; else bad "RELEASE_NOTES.md starts with v${top:-?}, not v$V (run the kit's finish script)"; fi
if [ -f "docs/release-v$V.md" ]; then ok "docs/release-v$V.md exists"; else bad "docs/release-v$V.md is missing"; fi
if grep -q "adminpanel_${V}_all" "docs/release-v$V.md" 2>/dev/null; then ok "release notes name adminpanel_${V}_all.deb"; else bad "docs/release-v$V.md does not mention adminpanel_${V}_all.deb"; fi
if grep -q "adminpanel_${V}_all" docs/INSTALL.md; then ok "docs/INSTALL.md names adminpanel_${V}_all.deb"; else bad "docs/INSTALL.md still names another version"; fi
missing=""
for f in $(grep -oE 'screenshots/[A-Za-z0-9_.-]+\.png' README.md | sort -u); do [ -f "$f" ] || missing="$missing ${f#screenshots/}"; done
if [ -z "$missing" ]; then ok "every screenshot the README shows is in screenshots/"; else bad "README shows screenshots that are not there:$missing (take them: tools/screenshots.py, see the README)"; fi
if grep -Eq "[Vv]ersion ${V//./\\.}" README.md; then ok "README.md names version $V"; else wn "README.md does not say 'version $V'"; fi

section "Code"
badpy=0
for f in ./*.py packaging/live/sbin/adminpanel-* packaging/files/usr/sbin/adminpanel-*; do
    [ -f "$f" ] || continue
    case "$f" in *.py) ;; *) head -1 "$f" | grep -q python || continue;; esac
    python3 - "$f" <<'PY' 2>$TMPD/ap-compile.txt || { bad "syntax error in $f: $(tail -1 $TMPD/ap-compile.txt)"; badpy=1; }
import sys
compile(open(sys.argv[1]).read(), sys.argv[1], "exec")
PY
done
[ "$badpy" = 0 ] && ok "every Python file and helper compiles"
if python3 -m pyflakes --version >/dev/null 2>&1; then
    pyfiles="$(ls ./*.py; for f in packaging/live/sbin/adminpanel-*; do head -1 "$f" | grep -q python && echo "$f"; done)"
    all="$(echo "$pyfiles" | xargs python3 -m pyflakes 2>&1 | grep -v '^\./app\.py:.*imported but unused')"  # app.py imports routers for side effects
    real="$(echo "$all" | grep -v 'imported but unused' | grep .)"
    unused="$(echo "$all" | grep -c 'imported but unused')"
    if [ -z "$real" ]; then ok "pyflakes finds no undefined names or errors"; else bad "pyflakes:"; echo "$real" | head -10 | sed 's/^/        /'; fi
    [ "$unused" -gt 0 ] && wn "$unused unused import(s) (harmless, tidy when convenient: python3 -m pyflakes *.py)"
else wn "pyflakes is not installed (sudo apt install python3-pyflakes), so undefined names were not checked"; fi
badsh=0
for f in ./*.sh tools/*.sh packaging/*.sh packaging/debian/* packaging/files/usr/sbin/adminpanel-*; do
    [ -f "$f" ] || continue
    head -1 "$f" | grep -Eq 'bash|/sh' || continue
    bash -n "$f" 2>$TMPD/ap-sh.txt || { bad "shell syntax error in $f: $(head -1 $TMPD/ap-sh.txt)"; badsh=1; }
done
[ "$badsh" = 0 ] && ok "every shell script parses"
if have node; then
    badjs=0
    for f in static/*.js static/page/*.js; do [ -f "$f" ] || continue; node --check "$f" 2>$TMPD/ap-js.txt || { bad "JavaScript error in $f: $(head -1 $TMPD/ap-js.txt)"; badjs=1; }; done
    [ "$badjs" = 0 ] && ok "every JavaScript file parses"
else wn "node is not installed, so the page scripts were not checked"; fi
VISUDO="$(command -v visudo || true)"; [ -z "$VISUDO" ] && [ -x /usr/sbin/visudo ] && VISUDO=/usr/sbin/visudo
if [ -n "$VISUDO" ]; then      # /usr/sbin is not on a normal user's PATH on Debian (6.57.2)
    bads=0
    for f in packaging/files/usr/share/adminpanel/sudoers/*; do
        [ -f "$f" ] || continue
        r="$("$VISUDO" -cf "$f" 2>&1)"
        echo "$r" | grep -q "parsed OK" || { bad "sudoers file $f: $r"; bads=1; }
    done
    [ "$bads" = 0 ] && ok "every sudoers file parses"
else wn "visudo is not installed, so the sudoers files were not checked"; fi

section "Tests"
echo "      (tests run with: $PY)"
# 7.9.82: several tests at a time: as many as the machine has cores (at least 2, since much of a test's time is waiting),
# as long as the free memory allows about 200 MB each (a test peaks near 155 MB), at most 4; RELEASE_JOBS=N sets it. The ones that build packages or run the release tools, or use the repo's own data folder, run
# alone after the others. A test that fails while others ran beside it is run once more on its own: if it passes then,
# it counts as passed, with a WARN naming it (it may depend on timing). The results are listed in name order, as before.
SERIAL=" test_apply_kit.py test_apt_publish.py test_build_noprompt.py test_ci_release.py test_dnf_repo.py test_osfamily.py test_release.py test_screenshots_tool.py test_rhel.py "
jobs_for() {
    local cores mem j
    cores=$(nproc 2>/dev/null || echo 1)
    mem=$(awk '/^MemAvailable:/ {print int($2 / 1024)}' /proc/meminfo 2>/dev/null || echo 200)
    j=$cores; [ "$j" -lt 2 ] && j=2; [ $((mem / 200)) -lt "$j" ] && j=$((mem / 200)); [ "$j" -gt 4 ] && j=4; [ "$j" -lt 1 ] && j=1
    echo "$j"
}
JOBS="${RELEASE_JOBS:-$(jobs_for)}"
case "$JOBS" in ''|*[!0-9]*|0) JOBS=1 ;; esac
TD="$TMPD/tests"; mkdir -p "$TD"
run_one() {     # $1: the test file. Writes its output and exit code beside each other in $TD.
    local t="$1" b tt; b="$(basename "$1")"
    # 7.9.85: each test gets a temporary folder of its own (TMPDIR), removed when it ends. Tests leave their temporary
    # files behind, and over many release checks they filled /tmp ("Disk quota exceeded": /tmp is often a tmpfs with a
    # limit for each user) until every test failed.
    # 7.9.86: in $TD, which the side-by-side runs are given (7.9.85 used $TMPD, which they were not, so it asked for /run.*)
    tt="$(mktemp -d "$TD/run.XXXXXX" 2>/dev/null)" || tt=""
    # 7.9.73: stdin from /dev/null, so nothing a test runs can ever stop at a password prompt (polkit and sudo ask only on a terminal)
    TMPDIR="${tt:-${TMPDIR:-/tmp}}" PYTHONPATH=. timeout "$TLIMIT" "$PY" "$t" > "$TD/$b.out" 2>&1 </dev/null
    echo $? > "$TD/$b.rc"
    [ -n "$tt" ] && rm -rf "$tt"
    return 0
}
# 7.9.85: room for the tests' temporary files, first. A full /tmp (or a user's limit on it) fails nearly every test with
# messages that do not say why; this says why once, and how to clear what earlier runs left.
tmp_room() {
    local base="${TMPDIR:-/tmp}" free old n sz
    free=$(df -Pk "$TMPD" 2>/dev/null | awk 'NR==2 {print int($4 / 1024)}')
    old=$(find "$base" -maxdepth 1 -user "$(id -u)" -name 'tmp*' -mmin +60 2>/dev/null)
    n=$(printf '%s' "$old" | grep -c . || true)
    sz=$( [ "$n" -gt 0 ] && printf '%s\n' "$old" | xargs -d '\n' du -sm 2>/dev/null | awk '{s += $1} END {print s + 0}' || echo 0)
    if ! dd if=/dev/zero of="$TMPD/room" bs=1M count=300 status=none 2>/dev/null; then
        rm -f "$TMPD/room"
        bad "no room for the tests' temporary files in $base (a 300 MB file could not be written: ${free:-?} MB free, or your own limit there is reached)"
        [ "$n" -gt 0 ] && echo "      $n temporary folder(s) of yours from earlier runs take ${sz} MB. Remove them: find $base -maxdepth 1 -user \$USER -name 'tmp*' -mmin +60 -exec rm -rf {} +"
        return 1
    fi
    rm -f "$TMPD/room"
    [ "$n" -gt 20 ] && wn "$n temporary folders of yours from earlier runs are in $base (${sz} MB). To clear them: find $base -maxdepth 1 -user \$USER -name 'tmp*' -mmin +60 -exec rm -rf {} +"
    return 0
}
if ls tests/test_*.py >/dev/null 2>&1 && tmp_room; then
    all=(tests/test_*.py); par=(); ser=()
    for t in "${all[@]}"; do case "$SERIAL" in *" $(basename "$t") "*) ser+=("$t") ;; *) par+=("$t") ;; esac; done
    total=${#all[@]}
    echo "      ($total tests, $JOBS at a time; ${#ser[@]} of them alone at the end. RELEASE_JOBS=1 runs them one at a time)"
    export -f run_one; export PY TD
    TLIMIT=$([ "$JOBS" -gt 1 ] && echo 240 || echo 180); export TLIMIT
    started=$(date +%s)
    # progress, every 20 seconds while they run
    ( while sleep 20; do n=$(ls "$TD"/*.rc 2>/dev/null | wc -l); [ "$n" -ge "$total" ] && break
        printf '      ... %d of %d tests done (%d s)\n' "$n" "$total" $(( $(date +%s) - started )); done ) &
    prog=$!
    printf '%s\0' "${par[@]}" | xargs -0 -n 1 -P "$JOBS" bash -c 'run_one "$1"' _
    for t in "${ser[@]}"; do run_one "$t"; done
    kill "$prog" 2>/dev/null; wait "$prog" 2>/dev/null
    printf '      (all %d run in %d s)\n' "$total" $(( $(date +%s) - started ))
    for t in "${all[@]}"; do
        b="$(basename "$t")"
        rc="$(cat "$TD/$b.rc" 2>/dev/null || echo 1)"; out="$(cat "$TD/$b.out" 2>/dev/null)"
        again=""
        if [ "$rc" != 0 ] && [ "$rc" != 77 ] && [ "$JOBS" -gt 1 ] && [ -n "${SERIAL##*" $b "*}" ] && ! echo "$out" | grep -q "ModuleNotFoundError"; then
            run_one "$t"; again="$(cat "$TD/$b.rc")"
            [ "$again" = 0 ] && { rc=0; } || out="$(cat "$TD/$b.out")"
        fi
        if [ "$rc" = 0 ]; then
            if [ "$again" = 0 ]; then wn "$b failed while other tests ran beside it, and passed on its own (it may depend on timing)"; else ok "$b"; fi
        elif [ "$rc" = 77 ]; then wn "$b $(echo "$out" | tail -1)"
        elif echo "$out" | grep -q "ModuleNotFoundError"; then
            m="$(echo "$out" | grep -o "No module named '[^']*'" | tail -1)"
            wn "$b skipped: $m (install it into the panel virtualenv: ./.venv/bin/pip install <name>)"
        else
            bad "$b"
            # 7.9.78: the lines that failed first (a test prints them as it goes), then its last line; the last lines alone
            # were often checks that passed
            { echo "$out" | grep -E '^(FAIL|Traceback|AssertionError|[A-Za-z]*Error)' | head -6; echo "$out" | tail -1; } | cut -c1-300 | sed 's/^/        /'
        fi
    done
elif ! ls tests/test_*.py >/dev/null 2>&1; then wn "no tests found in tests/"; fi

section "Security scan"
BANDIT=""
if "$PY" -m bandit --version >/dev/null 2>&1; then BANDIT="$PY -m bandit"; elif have bandit; then BANDIT="bandit"; fi      # in the panel's virtualenv, or on the PATH
if [ -n "$BANDIT" ]; then
    n="$($BANDIT -q -r . -x ./tests,./dist,./static,./.venv -ll -f txt 2>/dev/null | grep -c '^>> Issue')"
    if [ "$n" = 0 ]; then ok "bandit: no medium or high findings"; else bad "bandit reports $n new medium/high finding(s): run  $BANDIT -r . -x ./tests,./dist,./static,./.venv -ll  and read them. Fix the code, or if it is truly safe add  # nosec BXXX: reason  on that line"; fi
else wn "bandit is not installed (pip install bandit), so no security scan was run"; fi

if [ "$BUILD" = 1 ]; then
    section "Package"
    if bash packaging/build.sh >$TMPD/ap-build.txt 2>&1; then ok "packaging/build.sh succeeded"; else bad "the build failed:"; tail -6 $TMPD/ap-build.txt | sed 's/^/        /'; fi
    deb="dist/adminpanel_${V}_all.deb"
    if [ -f "$deb" ] && have dpkg-deb; then
        pv="$(dpkg-deb -f "$deb" Version)"
        if [ "$pv" = "$V" ]; then ok "the package says Version: $pv"; else bad "the package says Version: $pv, expected $V"; fi
        list="$(dpkg-deb -c "$deb")"
        mods="$(sed -n 's/^MODULES=(\(.*\))/\1/p' packaging/build.sh)"
        missing=""; for m in $mods; do echo "$list" | grep -q "/$m\.py$" || missing="$missing $m"; done
        if [ -z "$missing" ]; then ok "all $(echo $mods | wc -w) listed modules are inside the package"; else bad "modules missing from the package:$missing"; fi
        for f in static/index.html static/login.html static/app.css static/theme.js static/shell.js; do echo "$list" | grep -q "/$f\$" || bad "$f is not in the package"; done
        echo "$list" | grep -q "adminpanel-selfcheck" && ok "the self-check is in the package" || bad "adminpanel-selfcheck is not in the package"
        for fld in Depends Recommends Suggests; do v="$(dpkg-deb -f "$deb" $fld)"; [ -n "$v" ] && ok "$fld: $(echo "$v" | cut -c1-90)..." || wn "the package has no $fld line"; done
        printf '      size %s, sha256 %s\n' "$(du -h "$deb" | cut -f1)" "$(sha256sum "$deb" | cut -d' ' -f1)"
    else [ -f "$deb" ] || bad "$deb was not produced"; have dpkg-deb || wn "dpkg-deb is not installed, so the package contents were not checked"; fi
    # 7.2.0: the .rpm for Fedora and the RHEL family, made from the same files as the .deb
    rpmf="dist/adminpanel-${V}-1.noarch.rpm"
    if ! have rpmbuild; then wn "rpmbuild is not installed, so the .rpm for Fedora was not built (sudo apt install rpm)"
    elif [ -f "$deb" ] && bash packaging/rpm/build-rpm.sh "$deb" dist >$TMPD/ap-rpm.txt 2>&1 && [ -f "$rpmf" ]; then
        ok "packaging/rpm/build-rpm.sh made $(basename "$rpmf") from the same files"
        req="$(rpm -qpR "$rpmf" 2>/dev/null | tr '\n' ' ')"
        debian_names=""; for n in apt dpkg ufw unattended-upgrades adduser python3-venv iproute2 openssh-client procps passwd; do
            echo " $req " | grep -q " $n " && debian_names="$debian_names $n"; done
        if [ -z "$debian_names" ]; then ok "the .rpm asks only for Fedora's package names"; else bad "the .rpm asks for Debian package names:$debian_names"; fi
        nd="$(dpkg-deb -c "$deb" | grep -vc '/$')"; nr="$(rpm -qpl "$rpmf" 2>/dev/null | grep -c .)"
        printf '      %s files in the .deb (with its login message), %s paths in the .rpm (with its folders)\n' "$nd" "$nr"
    else bad "the .rpm build failed:"; tail -6 $TMPD/ap-rpm.txt | sed 's/^/        /'; fi
else section "Package"; wn "build skipped (--no-build)"; fi

if [ "$SELF" = 1 ]; then
    section "Self-check"
    if have adminpanel-selfcheck; then
        sudo adminpanel-selfcheck && ok "adminpanel-selfcheck passed" || bad "adminpanel-selfcheck reported failures"
    else wn "adminpanel-selfcheck is not installed here (install the .deb first: sudo apt install ./dist/adminpanel_${V}_all.deb)"; fi
fi

printf '\n%s passed, %s warnings, %s failed\n' "$pass" "$warns" "$fails"
if [ "$fails" -gt 0 ]; then echo "NOT ready to release. Fix the FAIL lines above."; exit 1; fi
echo "Ready to release. All at once (asks once, then tags, pushes, releases and publishes; run it again after a failure):"
echo "  tools/release.sh"
echo "Or step by step:"
echo "  git tag -a v$V -m 'AdminPanel v$V' && git push origin main v$V"
echo "  gh release create v$V dist/adminpanel_${V}_all.deb --title 'AdminPanel v$V' --notes-file docs/release-v$V.md --verify-tag --latest"
if [ -d "${APT_REPO:-$HOME/apt}/.git" ]; then
    echo "  tools/apt-publish.sh --push dist/adminpanel_${V}_all.deb    (publishes to ${APT_REPO:-$HOME/apt}, pushes and waits until it is live)"
fi
