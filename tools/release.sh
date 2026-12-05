#!/usr/bin/env bash
# Release the version in packaging/VERSION in one go (6.58.1). Run it inside the repo, after the update is applied
# and its "Docs for X" commit is made:
#
#   tools/release.sh            check, ask once, then tag, push, GitHub release, APT repository
#   tools/release.sh --yes      do not ask (for when you have already looked at the release check)
#   tools/release.sh --no-apt   leave out the APT repository step
#   tools/release.sh --local    7.2.1: make the GitHub release and publish the APT repository from this machine, as before,
#                               signed with the main key (when .github/workflows/release.yml is there, GitHub does both
#                               by default: this script then stops after the push, and GitHub asks you to approve the publish)
#
# The steps, in order; it stops at the first one that fails and says what to do:
#   1. the release check (tools/release-check.sh, which also builds dist/adminpanel_X_all.deb)
#   2. git tag -a vX, then git push origin main vX
#   3. gh release create vX with the .deb and docs/release-vX.md
#   4. tools/apt-publish.sh --push dist/adminpanel_X_all.deb (gpg asks for the key's passphrase here)
# Run it again after fixing a failure: steps that are already done are recognised and passed over (a tag on this
# commit, a pushed tag, an existing release, a version already in the APT repository), so nothing is done twice.
# It refuses a tag that points at another commit, and never moves, deletes or replaces a tag or a release.
set -euo pipefail
cd "$(git rev-parse --show-toplevel 2>/dev/null)" || { echo "Run this inside the AdminPanel repo." >&2; exit 1; }
YES=0; APT=1; LOCAL=0
for a in "$@"; do
    case "$a" in
        --yes) YES=1 ;;
        --no-apt) APT=0 ;;
        --local) LOCAL=1 ;;
        -h|--help) sed -n '2,16p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
        *) echo "Unknown option $a (see tools/release.sh --help)" >&2; exit 2 ;;
    esac
done

V="$(tr -d '[:space:]' < packaging/VERSION)"
T="v$V"
DEB="dist/adminpanel_${V}_all.deb"
NOTES="docs/release-v$V.md"
step() { printf '\n==> %s\n' "$*"; }
stop() { printf '\nSTOPPED: %s\n' "$1" >&2; [ -n "${2:-}" ] && printf '%s\n' "$2" >&2; exit 1; }

# ---- before anything: what can be checked without changing anything
step "Releasing AdminPanel $V"
[[ "$V" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] || stop "packaging/VERSION says \"$V\", not a version like 6.58.1."
[ "$(git branch --show-current)" = main ] || stop "you are on branch \"$(git branch --show-current)\", not main." "Switch with: git checkout main"
[ -z "$(git status --porcelain --untracked-files=no)" ] || stop "there are changes that are not committed:" "$(git status --short --untracked-files=no)"
[ -f "$NOTES" ] || stop "$NOTES is missing, so the GitHub release would have no notes."
grep -q "^## v$V" RELEASE_NOTES.md || stop "RELEASE_NOTES.md has no \"## v$V\" section. Apply the update kit fully (it adds it in the \"Docs for $V\" commit)."
command -v gh >/dev/null || stop "gh (GitHub's command-line tool) is not installed." "Install it: sudo apt install gh, then: gh auth login"
gh auth status >/dev/null 2>&1 || stop "gh is not signed in to GitHub." "Sign in: gh auth login"
HEAD="$(git rev-parse HEAD)"
if git rev-parse -q --verify "refs/tags/$T" >/dev/null; then
    [ "$(git rev-parse "$T^{commit}")" = "$HEAD" ] || stop "the tag $T already exists here, on another commit ($(git log -1 --format='%h %s' "$T^{commit}"))." "A released version is never moved. Release a new version instead."
fi
refs="$(git ls-remote --tags origin "refs/tags/$T" "refs/tags/$T^{}" 2>/dev/null)" || stop "could not reach GitHub (git ls-remote origin)." "Check the network, then run it again."
remote_tag="$(printf '%s\n' "$refs" | awk -v t="refs/tags/$T^{}" '$2==t{print $1}')"          # an annotated tag: the commit it is on
[ -n "$remote_tag" ] || remote_tag="$(printf '%s\n' "$refs" | awk -v t="refs/tags/$T" '$2==t{print $1}')"
if [ -n "$remote_tag" ] && [ "$remote_tag" != "$HEAD" ]; then
    stop "GitHub already has the tag $T on another commit." "A released version is never moved. Release a new version instead."
fi
# 7.2.1: with the release workflow, GitHub builds, releases and (after your approval) publishes; this machine tags and pushes
CI=0
[ -f .github/workflows/release.yml ] && [ "$LOCAL" = 0 ] && CI=1 && APT=0
if [ "$APT" = 1 ] && [ ! -d "${APT_REPO:-$HOME/apt}/.git" ]; then
    echo "NOTE: no APT repository at ${APT_REPO:-$HOME/apt}, so that step is left out (or use --no-apt to say so)."
    APT=0
fi
# 6.62.3: everything done already (for example the previous version, run again by mistake): say so, change nothing
if [ "$remote_tag" = "$HEAD" ] && gh release view "$T" >/dev/null 2>&1 \
   && { [ "$APT" = 0 ] || [ -f "${APT_REPO:-$HOME/apt}/pool/main/a/adminpanel/adminpanel_${V}_all.deb" ]; }; then
    printf '\nAdminPanel %s is released already: the tag is on GitHub, the GitHub release exists%s. Nothing to do.\n' "$V" "$([ "$APT" = 1 ] && echo ' and the APT repository has it')"
    echo "To release a newer version, apply its kit first (tools/apply-kit.sh KIT SHA256), or both in one go: tools/apply-kit.sh --release KIT SHA256"
    exit 0
fi
git log -1 --format='Commit: %h %s' HEAD
case "$(git log -1 --format=%s HEAD)" in "Docs for $V") ;; *) echo "NOTE: the newest commit is not \"Docs for $V\". If you have not applied the whole update kit, stop now (Ctrl+C)." ;; esac

# ---- 1. the release check (builds the .deb)
step "1/4 Release check"
bash tools/release-check.sh || stop "the release check found problems (the FAIL lines above). Nothing was tagged or pushed." "Fix them, then run tools/release.sh again."
[ -f "$DEB" ] || stop "$DEB was not built."
[ "$(dpkg-deb -f "$DEB" Version)" = "$V" ] || stop "$DEB says it is version $(dpkg-deb -f "$DEB" Version), not $V."
[ -z "$(git status --porcelain --untracked-files=no)" ] || stop "the release check left changes in tracked files:" "$(git status --short --untracked-files=no)"

if [ "$YES" = 0 ]; then
    if [ "$CI" = 1 ]; then
        printf '\nRelease %s now? This tags %s and pushes main and the tag to GitHub, which then builds and releases it, and asks you to approve publishing the APT repository.\n' \
            "$V" "$(git rev-parse --short HEAD)"
    else
        printf '\nRelease %s now? This tags %s, pushes main and the tag to GitHub, makes the GitHub release%s.\n' \
            "$V" "$(git rev-parse --short HEAD)" "$([ "$APT" = 1 ] && echo ' and publishes to the APT repository')"
    fi
    # 6.63.1: keys pressed while the check ran (an arrow key, Enter) wait in the terminal and would come before the
    # answer; throw them away first, and ignore what is left of such keys in the answer
    python3 -c 'import termios; termios.tcflush(open("/dev/tty"), termios.TCIFLUSH)' 2>/dev/null || true
    printf 'Type yes to go on: '
    read -r answer </dev/tty || answer=""
    answer="$(printf '%s' "$answer" | sed 's/\x1b\[[0-9;]*[A-Za-z~]//g; s/\x1bO[A-Za-z]//g' | tr -d '\000-\037\177' | tr '[:upper:]' '[:lower:]' | sed 's/^ *//; s/ *$//')"
    [ "$answer" = yes ] || stop "not released: the answer was \"$answer\", not yes. Nothing was tagged or pushed." "Run tools/release.sh again (it passes over what is done)."
fi

# ---- 2. tag and push
step "2/4 Tag and push"
if git rev-parse -q --verify "refs/tags/$T" >/dev/null; then
    echo "The tag $T is already on this commit."
else
    git tag -a "$T" -m "AdminPanel $T"
    echo "Tagged $T."
fi
git push origin main "$T" || stop "the push failed. The tag $T is made here." "Look at the message above, then run tools/release.sh again. If GitHub refused it because of the workflow file (.github/workflows), allow that once with: gh auth refresh -s workflow"

# 7.2.1: GitHub takes it from here
if [ "$CI" = 1 ]; then
    step "3/4 and 4/4: on GitHub"
    echo "GitHub now runs the release check, builds the .deb and the .rpm and makes the release $T."
    echo "Then it asks you to approve publishing the APT repository: open the run on GitHub (or the GitHub app) and approve it."
    echo "Follow it here:  gh run watch \$(gh run list --workflow release.yml --limit 1 --json databaseId --jq '.[0].databaseId')"
    echo "Releases page:   https://github.com/kofas3690/AdminPanel/releases/tag/$T"
    echo "To do it all from this machine instead (signed with the main key): tools/release.sh --local"
    exit 0
fi

# ---- 3. GitHub release
step "3/4 GitHub release"
if gh release view "$T" >/dev/null 2>&1; then
    echo "The GitHub release $T already exists; it is left as it is."
else
    RPM="dist/adminpanel-${V}-1.noarch.rpm"           # 7.2.0: the .rpm for Fedora and the RHEL family, when it was built
    [ -f "$RPM" ] || RPM=""
    gh release create "$T" "$DEB" ${RPM:+"$RPM"} --title "AdminPanel $T" --notes-file "$NOTES" --verify-tag --latest \
        || stop "making the GitHub release failed. The tag is pushed." "Run tools/release.sh again; it goes on from here."
fi

# ---- 4. APT repository
if [ "$APT" = 1 ]; then
    step "4/4 APT repository (gpg asks for the key's passphrase now: type it and press Enter)"
    RPM="dist/adminpanel-${V}-1.noarch.rpm"           # 7.8.0: and the dnf repository, when the .rpm was built
    [ -f "$RPM" ] && command -v createrepo_c >/dev/null || RPM=""
    [ -f "dist/adminpanel-${V}-1.noarch.rpm" ] && [ -z "$RPM" ] && echo "NOTE: the dnf repository is left out: sudo apt install rpm createrepo-c, then run this again."
    bash tools/apt-publish.sh --push "$DEB" ${RPM:+"$RPM"} \
        || stop "publishing to the APT repository failed. The GitHub release is done; the APT repository was put back as it was." \
                "Run tools/release.sh again (it passes over what is done), or only: tools/apt-publish.sh --push $DEB"
else
    step "4/4 APT repository: left out"
fi

step "Released AdminPanel $V"
echo "GitHub: $(gh release view "$T" --json url --jq .url 2>/dev/null || echo "https://github.com/kofas3690/AdminPanel/releases/tag/$T")"
[ "$APT" = 1 ] && echo "Servers with the APT repository get it with: sudo apt update && sudo apt upgrade"
exit 0
