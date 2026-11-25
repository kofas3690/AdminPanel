#!/bin/bash
# Publish AdminPanel to your own signed APT repository (6.49.0), so others install and update it with apt.
#
#   tools/apt-publish.sh dist/adminpanel_6.49.0_all.deb    add a release, rebuild the index, sign it
#   tools/apt-publish.sh --resign                           sign the index again (needed when it expires, see --valid-days)
#   tools/apt-publish.sh --check                            only run the safety checks and show the key's fingerprint
#
# Options (or the environment variables in brackets):
#   --repo DIR        the checkout of the APT repository, e.g. kofas3690/apt served by GitHub Pages   [APT_REPO, default ~/apt]
#   --key ID          the GPG key that signs it                                   [APT_KEY, default: your git user.email]
#   --valid-days N    the signed index expires after N days, so nobody can keep serving an old one and hide a fix.
#                     Then run --resign (and push) before it expires, e.g. monthly. 0 = never expires  [APT_VALID_DAYS, default 0]
#
# It refuses to publish when:
#   * anything that looks like a private key is inside the APT repository folder or this source folder (it would be public)
#   * a package is not AdminPanel ("Package: adminpanel", "Architecture: all"), so the repository can never offer
#     anything else, such as a replacement for a system package
#   * a version is already published with different contents (people who have it would get a mismatch)
#   * the signing key is not here, or has expired
# After it runs: cd to the repository, commit and push. Nothing is pushed for you.
set -euo pipefail

REPO="${APT_REPO:-$HOME/apt}"
KEY="${APT_KEY:-$(git -C "$(dirname "$0")" config user.email 2>/dev/null || true)}"
DAYS="${APT_VALID_DAYS:-0}"
MODE=publish
DEBS=()
SRC="$(cd "$(dirname "$0")/.." && pwd)"

die() { echo "REFUSED: $*" >&2; exit 1; }
usage() { sed -n '2,23p' "$0" | sed 's/^# \{0,1\}//'; exit "${1:-0}"; }

while [ $# -gt 0 ]; do
    case "$1" in
        --repo) REPO="${2:?--repo needs a folder}"; shift 2 ;;
        --key) KEY="${2:?--key needs a key id or email}"; shift 2 ;;
        --valid-days) DAYS="${2:?--valid-days needs a number}"; shift 2 ;;
        --resign) MODE=resign; shift ;;
        --check) MODE=check; shift ;;
        -h|--help) usage 0 ;;
        -*) echo "Unknown option $1" >&2; usage 2 ;;
        *) DEBS+=("$1"); shift ;;
    esac
done

[[ "$DAYS" =~ ^[0-9]{1,4}$ ]] || die "--valid-days must be a whole number of days (0 = never expires)"
[ "$MODE" = publish ] && [ ${#DEBS[@]} -eq 0 ] && usage 2
[ "$MODE" != publish ] && [ ${#DEBS[@]} -gt 0 ] && die "give packages only when publishing, not with --$MODE"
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
if [ -n "$EXP" ] && [ "$EXP" -lt $(( $(date +%s) + 90*86400 )) ]; then
    echo "WARNING: the signing key expires on $(date -d "@$EXP" +%F). Extend it soon: gpg --quick-set-expire $FPR 5y, then --resign and push." >&2
fi
grep -q "$FPR" "$SRC/README.md" 2>/dev/null || echo "NOTE: README.md does not show the key's fingerprint yet. Put it there, so people can check the key they download:
      $FPR" >&2

if [ "$MODE" = check ]; then
    echo "Checks passed. Signing key fingerprint: $FPR"
    exit 0
fi

# ---- add packages
POOL="pool/main/a/adminpanel"
for deb in "${DEBS[@]}"; do
    [ -f "$deb" ] || die "$deb does not exist"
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
    install -Dm644 "$deb" "$REPO/$POOL/$name"
    echo "Added $name"
done

# ---- index and signatures
cd "$REPO"
[ -d "$POOL" ] && ls "$POOL"/*.deb >/dev/null 2>&1 || die "nothing is published yet. Give a package: tools/apt-publish.sh dist/adminpanel_X.Y.Z_all.deb"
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
tmp="$(mktemp)"; trap 'rm -f "$tmp"' EXIT
rm -f dists/stable/Release dists/stable/InRelease dists/stable/Release.gpg
apt-ftparchive "${opts[@]}" release dists/stable > "$tmp"
install -m644 "$tmp" dists/stable/Release
export GPG_TTY="$(tty 2>/dev/null || true)"
gpg --yes --local-user "$FPR" --clearsign -o dists/stable/InRelease dists/stable/Release
gpg --yes --local-user "$FPR" -abs -o dists/stable/Release.gpg dists/stable/Release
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
EOF
l="$(leak "$REPO")"; [ -z "$l" ] || die "a private key ended up in the repository: $l"

echo
echo "Published: $(cd "$POOL" && ls -1 *.deb | sort -V | tr '\n' ' ')"
if [ "$DAYS" -gt 0 ]; then echo "The index expires on $(date -d "+$DAYS days" +%F). Run tools/apt-publish.sh --resign --valid-days $DAYS (and push) before then."
else echo "The index does not expire."; fi
echo "Signing key fingerprint: $FPR"
echo "Now push it:"
echo "  cd $REPO && git add -A && git commit -m 'AdminPanel $(cd "$POOL" && ls -1 *.deb | sort -V | tail -1 | sed 's/adminpanel_\(.*\)_all.deb/\1/')' && git push"
