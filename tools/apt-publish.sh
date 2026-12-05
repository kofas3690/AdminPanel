#!/bin/bash
# Publish AdminPanel to your own signed APT repository (6.49.0), so others install and update it with apt.
#
#   tools/apt-publish.sh dist/adminpanel_6.49.0_all.deb    add a release, rebuild the index, sign it
#   tools/apt-publish.sh --resign                           sign the index again (needed when it expires, see --valid-days)
#   tools/apt-publish.sh --check                            only run the safety checks and show the key's fingerprint
#   tools/apt-publish.sh --push dist/adminpanel_6.50.0_all.deb   the same, then commit, push and wait until it is live (6.50.0)
#
# Options (or the environment variables in brackets):
#   --repo DIR        the checkout of the APT repository, e.g. kofas3690/apt served by GitHub Pages   [APT_REPO, default ~/apt]
#   --key ID          the GPG key that signs it                                   [APT_KEY, default: your git user.email]
#   --valid-days N    the signed index expires after N days, so nobody can keep serving an old one and hide a fix.
#                     Then run --resign (and push) before it expires, e.g. monthly. 0 = never expires  [APT_VALID_DAYS, default 0]
#   --push            after publishing: commit in the APT repository (as this source folder's git user), push, and wait
#                     until the web address serves the new signed index. Refuses to start if the APT repository has
#                     changes of its own or cannot be brought up to date first (git pull --ff-only)
#   --url URL         the address people add to apt, to check it is live      [APT_URL, default from the GitHub remote:
#                     github.com/OWNER/REPO -> https://OWNER.github.io/REPO]
#   --wait SECONDS    how long --push waits for GitHub Pages                                         [APT_WAIT, default 300]
#
# 7.8.0: give the .rpm too (dist/adminpanel-X.Y.Z-1.noarch.rpm) and it also publishes a dnf repository in the same
# place, under rpm/: the .rpm signed with the same key (rpmsign), its index (createrepo_c) with a signed repomd.xml,
# and rpm/adminpanel.repo for servers to download. Needs: sudo apt install rpm createrepo-c
#
# 7.2.1: it signs with exactly one key, the main key unless APT_SIGNER names a subkey's fingerprint (GitHub's release
# workflow signs with the signing subkey only; the main key never leaves your machine). APT_PASSPHRASE_FILE: read the
# passphrase from that file instead of asking (the workflow's secret); without it gpg asks as before.
#
# It refuses to publish when:
#   * anything that looks like a private key is inside the APT repository folder or this source folder (it would be public)
#   * a package is not AdminPanel ("Package: adminpanel", "Architecture: all"), so the repository can never offer
#     anything else, such as a replacement for a system package
#   * a version is already published with different contents (people who have it would get a mismatch)
#   * the signing key is not here, or has expired
# Without --push nothing is committed or pushed: it prints the commands.
#
# Signing safely (6.57.1): before it changes anything it signs a small test text, so gpg asks for the key's passphrase
# first (gpg then remembers it for a few minutes). If that fails, for example "signing failed: Timeout" because no one
# typed the passphrase, nothing has been changed. If anything fails later, it undoes its own changes in the APT
# repository (the copied packages, the index, the signatures), so a failed run never leaves it half-published.
set -euo pipefail

REPO="${APT_REPO:-$HOME/apt}"
KEY="${APT_KEY:-$(git -C "$(dirname "$0")" config user.email 2>/dev/null || true)}"
DAYS="${APT_VALID_DAYS:-0}"
MODE=publish
DEBS=()
RPMS=()
SRC="$(cd "$(dirname "$0")/.." && pwd)"

die() { echo "REFUSED: $*" >&2; exit 1; }
STARTED=0; DONE=0; SAVED=""; tmp=""; COPIED=()
finish() {      # on every exit: remove temporary files; after a failure part-way, put the APT repository back
    local rc=$?
    [ -n "$tmp" ] && rm -f "$tmp"
    if [ "$STARTED" = 1 ] && [ "$DONE" = 0 ]; then
        echo "Undoing this run's changes in $REPO..." >&2
        for f in ${COPIED[@]+"${COPIED[@]}"}; do rm -f "$REPO/$f"; done
        (cd "$REPO" && rmdir -p --ignore-fail-on-non-empty pool/main/a/adminpanel 2>/dev/null) || true
        rm -rf "$REPO/dists"
        [ -d "$SAVED/dists" ] && cp -a "$SAVED/dists" "$REPO/dists"
        for f in key.asc fingerprint.txt README.md .nojekyll; do
            rm -f "$REPO/$f"; [ -e "$SAVED/$f" ] && cp -a "$SAVED/$f" "$REPO/$f"
        done
        rm -rf "$REPO/rpm/repodata" "$REPO/rpm/adminpanel.repo"          # 7.8.0: the dnf repository's index too
        [ -d "$SAVED/repodata" ] && cp -a "$SAVED/repodata" "$REPO/rpm/repodata"
        [ -e "$SAVED/adminpanel.repo" ] && cp -a "$SAVED/adminpanel.repo" "$REPO/rpm/adminpanel.repo"
        rmdir "$REPO/rpm" 2>/dev/null || true
        echo "Undone: $REPO is as it was before this run. Nothing was published." >&2
        [ "$rc" = 0 ] && rc=1
    fi
    [ -n "$SAVED" ] && rm -rf "$SAVED"
    exit "$rc"
}
trap finish EXIT
trap 'echo >&2; echo "Stopped." >&2; exit 130' INT TERM
usage() { sed -n '2,30p' "$0" | sed 's/^# \{0,1\}//'; exit "${1:-0}"; }
PUSH=0
URL="${APT_URL:-}"
WAIT="${APT_WAIT:-300}"

while [ $# -gt 0 ]; do
    case "$1" in
        --repo) REPO="${2:?--repo needs a folder}"; shift 2 ;;
        --key) KEY="${2:?--key needs a key id or email}"; shift 2 ;;
        --valid-days) DAYS="${2:?--valid-days needs a number}"; shift 2 ;;
        --resign) MODE=resign; shift ;;
        --check) MODE=check; shift ;;
        --push) PUSH=1; shift ;;
        --url) URL="${2:?--url needs an address}"; shift 2 ;;
        --wait) WAIT="${2:?--wait needs seconds}"; shift 2 ;;
        -h|--help) usage 0 ;;
        -*) echo "Unknown option $1" >&2; usage 2 ;;
        *.rpm) RPMS+=("$1"); shift ;;
        *) DEBS+=("$1"); shift ;;
    esac
done

[[ "$DAYS" =~ ^[0-9]{1,4}$ ]] || die "--valid-days must be a whole number of days (0 = never expires)"
[[ "$WAIT" =~ ^[0-9]{1,5}$ ]] || die "--wait must be a whole number of seconds"
[ "$PUSH" = 1 ] && [ "$MODE" = check ] && die "--push publishes; it cannot go with --check"
[ "$MODE" = publish ] && [ ${#DEBS[@]} -eq 0 ] && [ ${#RPMS[@]} -eq 0 ] && usage 2
[ "$MODE" != publish ] && [ $(( ${#DEBS[@]} + ${#RPMS[@]} )) -gt 0 ] && die "give packages only when publishing, not with --$MODE"
if [ ${#RPMS[@]} -gt 0 ]; then
    for t in rpm rpmsign createrepo_c; do
        command -v "$t" >/dev/null || die "$t is missing (needed for the .rpm). Run: sudo apt install rpm createrepo-c"
    done
fi
for t in apt-ftparchive gpg dpkg-deb sha256sum gzip; do
    command -v "$t" >/dev/null || die "$t is missing. Run: sudo apt install apt-utils gnupg dpkg"
done
[ -d "$REPO" ] || die "$REPO does not exist. Make it first, e.g.: cd ~ && gh repo create kofas3690/apt --public --clone"
REPO="$(cd "$REPO" && pwd)"
[ "$REPO" != "$SRC" ] || die "the APT repository must be its own folder, not this source folder"
case "$REPO/" in "$SRC"/*) die "the APT repository must not be inside this source folder";; esac

# ---- safety checks
KEYLINE='^-----BEGIN (PGP PRIVATE KEY BLOCK|OPENSSH PRIVATE KEY|RSA PRIVATE KEY|EC PRIVATE KEY|PRIVATE KEY)-----'
leak() {    # files that hold a private key: in a git folder the files git would publish (not ignored ones), else every file
    if git -C "$1" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
        (cd "$1" && git ls-files -z -co --exclude-standard | xargs -0 -r grep -lsIE "$KEYLINE" -- 2>/dev/null | head -5) || true
    else
        grep -rlsIE --exclude-dir=.git "$KEYLINE" "$1" 2>/dev/null | head -5 || true
    fi
}
l="$(leak "$REPO")"; [ -z "$l" ] || die "a private key is inside the APT repository, which is public. Move it somewhere safe (offline):
$l"
l="$(leak "$SRC")"; [ -z "$l" ] || die "a private key is inside the AdminPanel source folder. Move it somewhere safe (offline):
$l"

[ -n "$KEY" ] || die "no signing key named. Set it: git config user.email, or --key, or APT_KEY"
gpg --batch --list-secret-keys "$KEY" >/dev/null 2>&1 || die "no secret key \"$KEY\" here. Make one: gpg --quick-gen-key \"AdminPanel APT <$KEY>\" rsa4096 sign 5y"
FPR="$(gpg --batch --with-colons --list-keys "$KEY" | awk -F: '$1=="fpr"{print $10; exit}')"
EXP="$(gpg --batch --with-colons --list-keys "$KEY" | awk -F: '$1=="pub"{print $7; exit}')"
VALIDITY="$(gpg --batch --with-colons --list-keys "$KEY" | awk -F: '$1=="pub"{print $2; exit}')"
case "$VALIDITY" in e|r|d) die "the key $FPR is expired or revoked. Extend it: gpg --quick-set-expire $FPR 5y" ;; esac
# 7.2.1: the key that signs. "!" makes gpg use exactly that key: without it, gpg would pick the newest signing subkey,
# which servers that have not yet installed 7.2.1 (and so its key with the subkey) cannot check.
SIGNER="${APT_SIGNER:-$FPR}"; SIGNER="${SIGNER%!}"
[[ "$SIGNER" =~ ^[0-9A-Fa-f]{40}$ ]] || die "APT_SIGNER must be a key's full fingerprint (40 hex characters)"
if [ "$SIGNER" != "$FPR" ]; then
    subline="$(gpg --batch --with-colons --list-keys "$FPR" | awk -F: -v f="$SIGNER" '$1=="sub"{v=$2; e=$7; c=$12} $1=="fpr" && toupper($10)==toupper(f){print v ":" e ":" c; exit}')"
    [ -n "$subline" ] || die "APT_SIGNER $SIGNER is not a subkey of $FPR"
    case "${subline%%:*}" in e|r|d) die "the signing subkey $SIGNER is expired or revoked. Make a new one (docs/RELEASING.md)" ;; esac
    case "${subline##*:}" in *s*) ;; *) die "the subkey $SIGNER cannot sign" ;; esac
    sexp="$(echo "$subline" | cut -d: -f2)"
    if [ -n "$sexp" ] && [ "$sexp" -lt $(( $(date +%s) + 60*86400 )) ]; then
        echo "WARNING: the signing subkey expires on $(date -d "@$sexp" +%F). Extend it: gpg --quick-set-expire $FPR 2y $SIGNER (then update the secret, docs/RELEASING.md)." >&2
    fi
fi
SIGN=(--local-user "$SIGNER!")
if [ -n "${APT_PASSPHRASE_FILE:-}" ]; then
    [ -r "$APT_PASSPHRASE_FILE" ] || die "APT_PASSPHRASE_FILE $APT_PASSPHRASE_FILE cannot be read"
    SIGN=(--batch --pinentry-mode loopback --passphrase-file "$APT_PASSPHRASE_FILE" "${SIGN[@]}")
fi
if [ -n "$EXP" ] && [ "$EXP" -lt $(( $(date +%s) + 90*86400 )) ]; then
    echo "WARNING: the signing key expires on $(date -d "@$EXP" +%F). Extend it soon: gpg --quick-set-expire $FPR 5y, then --resign and push." >&2
fi
grep -q "$FPR" "$SRC/README.md" 2>/dev/null || echo "NOTE: README.md does not show the key's fingerprint yet. Put it there, so people can check the key they download:
      $FPR" >&2

if [ "$MODE" = check ]; then
    echo "Checks passed. Signing key fingerprint: $FPR"
    exit 0
fi

# ---- --push: the APT repository must be clean and up to date before anything changes
if [ "$PUSH" = 1 ]; then
    command -v curl >/dev/null || die "curl is missing. Run: sudo apt install curl"
    git -C "$REPO" rev-parse --is-inside-work-tree >/dev/null 2>&1 || die "$REPO is not a git checkout, so --push cannot push it"
    REMOTE="$(git -C "$REPO" remote get-url origin 2>/dev/null)" || die "$REPO has no remote called origin"
    [ -z "$(git -C "$REPO" status --porcelain)" ] || die "$REPO has changes that are not committed. Look at them (cd $REPO && git status) and commit or undo them first, so --push publishes only this release"
    if git -C "$REPO" rev-parse --abbrev-ref '@{u}' >/dev/null 2>&1; then
        git -C "$REPO" pull --ff-only --quiet || die "could not bring $REPO up to date with git pull --ff-only. Sort that out first (cd $REPO && git status)"
    fi
    GNAME="$(git -C "$SRC" config user.name || true)"; GMAIL="$(git -C "$SRC" config user.email || true)"
    [ -n "$GNAME" ] && [ -n "$GMAIL" ] || die "set git config user.name and user.email in $SRC: --push commits with them"
    if [ -z "$URL" ]; then
        if [[ "$REMOTE" =~ github\.com[:/]([^/]+)/([^/]+)$ ]]; then
            URL="https://$(echo "${BASH_REMATCH[1]}" | tr 'A-Z' 'a-z').github.io/${BASH_REMATCH[2]%.git}"
        else
            die "cannot work out the web address from $REMOTE. Give it with --url"
        fi
    fi
    URL="${URL%/}"
fi

# ---- 7.8.0: check the .rpm files (nothing is copied yet). A signed copy differs from the built file, so "the same
# release" means the same payload (PAYLOADDIGEST), which signing leaves alone.
RPMDIR="rpm"
NEWRPM=()
for r in ${RPMS[@]+"${RPMS[@]}"}; do
    [ -f "$r" ] || die "$r does not exist"
    r="$(cd "$(dirname "$r")" && pwd)/$(basename "$r")"
    q="$(rpm -qp --nosignature --qf '%{NAME} %{VERSION} %{RELEASE} %{ARCH}' "$r" 2>/dev/null)" || die "$r is not an rpm package"
    read -r rn rv rr ra <<<"$q"
    [ "$rn" = adminpanel ] || die "$r is the package \"$rn\". Only AdminPanel is published here."
    [ "$ra" = noarch ] || die "$r is for \"$ra\"; AdminPanel is a noarch package"
    [[ "$rv" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] || die "$r has the version \"$rv\"; expected one like 7.8.0"
    [[ "$rr" =~ ^[0-9]+$ ]] || die "$r has the release \"$rr\"; expected a number"
    name="adminpanel-${rv}-${rr}.noarch.rpm"
    if [ -f "$REPO/$RPMDIR/$name" ]; then
        a="$(rpm -qp --nosignature --qf '%{PAYLOADDIGEST}' "$REPO/$RPMDIR/$name" 2>/dev/null)"
        b="$(rpm -qp --nosignature --qf '%{PAYLOADDIGEST}' "$r" 2>/dev/null)"
        if [ -n "$a" ] && [ "$a" = "$b" ]; then echo "Already published: $name (same contents)"; continue; fi
        die "$name is already published with different contents. Never replace a published version: release a new version instead."
    fi
    NEWRPM+=("$r|$name")
done

# ---- check the packages (nothing is copied yet)
POOL="pool/main/a/adminpanel"
ADDED=()
NEW=()          # "source|name" of the packages to copy
for deb in "${DEBS[@]}"; do
    [ -f "$deb" ] || die "$deb does not exist"
    deb="$(cd "$(dirname "$deb")" && pwd)/$(basename "$deb")"    # a full path: the copy happens later, inside the APT repository (6.57.2)
    pkg="$(dpkg-deb -f "$deb" Package 2>/dev/null)" || die "$deb is not a Debian package"
    ver="$(dpkg-deb -f "$deb" Version)"; arch="$(dpkg-deb -f "$deb" Architecture)"
    [ "$pkg" = adminpanel ] || die "$deb is the package \"$pkg\". Only AdminPanel is published here."
    [ "$arch" = all ] || die "$deb is for \"$arch\"; AdminPanel is an \"all\" package"
    [[ "$ver" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] || die "$deb has the version \"$ver\"; expected one like 6.49.0"
    name="adminpanel_${ver}_all.deb"
    if [ -f "$REPO/$POOL/$name" ]; then
        if [ "$(sha256sum < "$REPO/$POOL/$name")" = "$(sha256sum < "$deb")" ]; then
            echo "Already published: $name (same file)"; continue
        fi
        die "$name is already published with different contents. Never replace a published version: release a new version instead."
    fi
    NEW+=("$deb|$name")
    ADDED+=("$ver")
done

cd "$REPO"
if [ "$MODE" = publish ] && [ ${#ADDED[@]} -eq 0 ] && [ ${#NEWRPM[@]} -eq 0 ] && [ -f dists/stable/InRelease ]; then
    # every package given is already there, unchanged: leave the signed index as it is (6.50.1), so running the same
    # publish again changes nothing and pushes nothing. To sign the index again on purpose, use --resign.
    echo "Nothing new to publish: every package given is already in the repository. (--resign signs the index again.)"
    exit 0
fi
[ ${#NEW[@]} -gt 0 ] || [ ${#NEWRPM[@]} -gt 0 ] || { [ -d "$POOL" ] && ls "$POOL"/*.deb >/dev/null 2>&1; } || die "nothing is published yet. Give a package: tools/apt-publish.sh dist/adminpanel_X.Y.Z_all.deb"

# ---- unlock the key first (6.57.1): if gpg cannot sign now, stop before anything is changed
export GPG_TTY="$(tty 2>/dev/null || true)"
probe="$(mktemp)"; echo "AdminPanel APT signing check $(date +%s)" > "$probe"
echo "Checking that the key can sign (gpg may ask for its passphrase now; type it and press Enter)..."
if ! gpg --yes "${SIGN[@]}" --clearsign -o "$probe.asc" "$probe" || ! gpg --batch --verify "$probe.asc" >/dev/null 2>&1; then
    rm -f "$probe" "$probe.asc"
    die "the key $FPR could not sign, so nothing was changed in $REPO.
Run this command again on its own line (not pasted together with other commands) and type the passphrase when gpg asks.
If gpg says Timeout straight away, run first:  export GPG_TTY=\$(tty)"
fi
rm -f "$probe" "$probe.asc"

# ---- from here on, a failure undoes this run's changes in the APT repository (6.57.1)
SAVED="$(mktemp -d)"; STARTED=1; DONE=0; COPIED=()
[ -d dists ] && cp -a dists "$SAVED/"
for f in key.asc fingerprint.txt README.md .nojekyll; do [ -e "$f" ] && cp -a "$f" "$SAVED/"; done
[ -d "$RPMDIR/repodata" ] && cp -a "$RPMDIR/repodata" "$SAVED/"
[ -e "$RPMDIR/adminpanel.repo" ] && cp -a "$RPMDIR/adminpanel.repo" "$SAVED/"
for item in ${NEW[@]+"${NEW[@]}"}; do
    src="${item%%|*}"; name="${item#*|}"
    install -Dm644 "$src" "$POOL/$name"
    COPIED+=("$POOL/$name")
    echo "Added $name"
done

# ---- index and signatures
ARCHES="all amd64 arm64 armhf"
for a in $ARCHES; do
    d="dists/stable/main/binary-$a"; mkdir -p "$d"
    apt-ftparchive packages pool > "$d/Packages"
    gzip -9nkf "$d/Packages"
done
opts=(-o APT::FTPArchive::Release::Origin=AdminPanel -o APT::FTPArchive::Release::Label=AdminPanel
      -o APT::FTPArchive::Release::Suite=stable -o APT::FTPArchive::Release::Codename=stable
      -o "APT::FTPArchive::Release::Architectures=$ARCHES" -o APT::FTPArchive::Release::Components=main
      -o "APT::FTPArchive::Release::Description=AdminPanel, a web control panel for Ubuntu and Debian servers")
[ "$DAYS" -gt 0 ] && opts+=(-o "APT::FTPArchive::Release::ValidTime=$((DAYS*86400))")
tmp="$(mktemp)"
rm -f dists/stable/Release dists/stable/InRelease dists/stable/Release.gpg
apt-ftparchive "${opts[@]}" release dists/stable > "$tmp"
install -m644 "$tmp" dists/stable/Release
gpg --yes "${SIGN[@]}" --clearsign -o dists/stable/InRelease dists/stable/Release || die "signing the index failed"
gpg --yes "${SIGN[@]}" -abs -o dists/stable/Release.gpg dists/stable/Release || die "signing the index failed"
gpg --batch --verify dists/stable/InRelease >/dev/null 2>&1 || die "the new signature does not verify"
gpg --batch --armor --export "$FPR" > key.asc
grep -qE "$KEYLINE" key.asc && die "key.asc holds a private key"
printf '%s\n' "$FPR" > fingerprint.txt
touch .nojekyll
cat > README.md <<EOF
# AdminPanel APT repository

Signed packages of [AdminPanel](https://github.com/kofas3690/AdminPanel). Signing key fingerprint:

    $FPR

How to add it (and limit it to AdminPanel): see "Install with apt" in
[docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

Fedora, AlmaLinux and Rocky Linux (since 7.8.0): the dnf repository is in rpm/, with rpm/adminpanel.repo to download
into /etc/yum.repos.d. See "Install with dnf" in the same guide.
EOF
# ---- 7.8.0: the dnf repository, under rpm/, signed with the same key
if [ ${#NEWRPM[@]} -gt 0 ] || [ -d "$RPMDIR/repodata" ]; then
    GPGEXTRA="--batch --no-tty"
    [ -n "${APT_PASSPHRASE_FILE:-}" ] && GPGEXTRA="$GPGEXTRA --pinentry-mode loopback --passphrase-file $APT_PASSPHRASE_FILE"
    RPMSIGN=(--define "_gpg_name $SIGNER!" --define "_gpg_sign_cmd_extra_args $GPGEXTRA")
    [ -n "${GNUPGHOME:-}" ] && RPMSIGN+=(--define "_gpg_path $GNUPGHOME")
    for item in ${NEWRPM[@]+"${NEWRPM[@]}"}; do
        src="${item%%|*}"; name="${item#*|}"
        install -Dm644 "$src" "$RPMDIR/$name"
        COPIED+=("$RPMDIR/$name")
        rpmsign --addsign "${RPMSIGN[@]}" "$RPMDIR/$name" >/dev/null || die "signing $name failed"
        rpm -qp --qf '%{RSAHEADER:pgpsig}' "$RPMDIR/$name" 2>/dev/null | grep -qi "${SIGNER: -16}" \
            || die "$name was not signed with $SIGNER"
        echo "Added $name (signed)"
    done
    createrepo_c --quiet --update --no-database "$RPMDIR" >/dev/null || die "createrepo_c could not index $RPMDIR"
    rm -f "$RPMDIR/repodata/repomd.xml.asc"
    gpg --yes "${SIGN[@]}" --armor --detach-sign -o "$RPMDIR/repodata/repomd.xml.asc" "$RPMDIR/repodata/repomd.xml" || die "signing the dnf index failed"
    gpg --batch --verify "$RPMDIR/repodata/repomd.xml.asc" "$RPMDIR/repodata/repomd.xml" >/dev/null 2>&1 || die "the dnf index's signature does not verify"
    PAGES="$URL"
    if [ -z "$PAGES" ] && R="$(git -C "$REPO" remote get-url origin 2>/dev/null)" && [[ "$R" =~ github\.com[:/]([^/]+)/([^/]+)$ ]]; then
        PAGES="https://$(echo "${BASH_REMATCH[1]}" | tr 'A-Z' 'a-z').github.io/${BASH_REMATCH[2]%.git}"
    fi
    PAGES="${PAGES:-https://kofas3690.github.io/apt}"; PAGES="${PAGES%/}"
    {
        echo "# AdminPanel for Fedora, AlmaLinux and Rocky Linux. Install it with:"
        echo "#   sudo curl -fsSL -o /etc/yum.repos.d/adminpanel.repo $PAGES/rpm/adminpanel.repo"
        echo "# dnf shows the key's fingerprint the first time: it must be $FPR"
        echo "[adminpanel]"
        echo "name=AdminPanel"
        echo "baseurl=$PAGES/rpm"
        echo "enabled=1"
        echo "gpgcheck=1"
        echo "repo_gpgcheck=1"
        echo "gpgkey=$PAGES/key.asc"
        echo "includepkgs=adminpanel"
    } > "$RPMDIR/adminpanel.repo"
    chmod 644 "$RPMDIR/adminpanel.repo"
fi

l="$(leak "$REPO")"; [ -z "$l" ] || die "a private key ended up in the repository: $l"
DONE=1          # complete and signed: from here on nothing is undone (a failed push keeps its commit)

echo
echo "Published: $(cd "$POOL" && ls -1 *.deb | sort -V | tr '\n' ' ')$([ -d "$RPMDIR" ] && cd "$RPMDIR" && ls -1 *.rpm 2>/dev/null | sort -V | tr '\n' ' ')"
if [ "$DAYS" -gt 0 ]; then echo "The index expires on $(date -d "+$DAYS days" +%F). Run tools/apt-publish.sh --resign --valid-days $DAYS (and push) before then."
else echo "The index does not expire."; fi
echo "Signing key fingerprint: $FPR$([ "$SIGNER" != "$FPR" ] && echo " (signed with its subkey $SIGNER)")"
if [ "$PUSH" = 0 ]; then
    echo "Now push it (or run this again with --push):"
    echo "  cd $REPO && git add -A && git commit -m 'AdminPanel $(cd "$POOL" && ls -1 *.deb | sort -V | tail -1 | sed 's/adminpanel_\(.*\)_all.deb/\1/')' && git push"
    exit 0
fi

# ---- --push: commit, push, and wait until the address serves this exact signed index
git add -A
if git diff --cached --quiet; then
    echo "Nothing changed in $REPO, so nothing to push."
    exit 0
fi
if [ ${#ADDED[@]} -gt 0 ]; then MSG="AdminPanel ${ADDED[*]}"
elif [ ${#NEWRPM[@]} -gt 0 ]; then MSG="AdminPanel: the .rpm for dnf"
else MSG="Sign the index again"; fi
git -c user.name="$GNAME" -c user.email="$GMAIL" commit -q --author="$GNAME <$GMAIL>" -m "$MSG"
git push -q origin HEAD || die "the push failed. The commit is made in $REPO; push it by hand: cd $REPO && git push"
echo "Pushed: $MSG"
echo "Waiting up to ${WAIT}s for $URL to serve it..."
end=$(( $(date +%s) + WAIT ))
while :; do
    if curl -fsSL --max-time 15 "$URL/dists/stable/InRelease" 2>/dev/null | cmp -s - dists/stable/InRelease; then
        echo "Live: $URL serves the new signed index. People get it with: sudo apt update && sudo apt upgrade"
        exit 0
    fi
    [ "$(date +%s)" -lt "$end" ] || break
    sleep 10
done
echo "WARNING: pushed, but $URL does not serve the new index yet after ${WAIT}s. GitHub Pages may still be building." >&2
echo "Check later: curl -fsSL $URL/dists/stable/InRelease | head -5   (or the build: gh api repos/OWNER/REPO/pages/builds/latest --jq .status)" >&2
exit 0
