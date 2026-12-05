#!/usr/bin/env bash
# The publish step of GitHub's release workflow (7.2.1): signs the APT repository with the signing SUBKEY and pushes it.
# It runs only after Kofi approves the "apt-publish" environment, which alone holds these secrets:
#   APT_SIGNING_KEY         the secret part of the signing subkey only (gpg --armor --export-secret-subkeys SUBKEY!)
#   APT_SIGNING_PASSPHRASE  its passphrase (empty if it has none)
#   APT_DEPLOY_KEY          a private SSH key that can write to the APT repository (a deploy key there, nothing else)
# and the variable APT_SIGNER, the subkey's fingerprint. APT_REPO_URL: where the APT repository is cloned from
# (default git@github.com:kofas3690/apt.git). The .deb is the one the build step attached to the GitHub release.
# It refuses to run if the main key's secret part was given: that must never be on GitHub.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
die() { echo "::error::$*" >&2; echo "STOPPED: $*" >&2; exit 1; }
V="$(tr -d '[:space:]' < packaging/VERSION)"
DEB="dist/adminpanel_${V}_all.deb"
[ -s "$DEB" ] || die "$DEB is not here (download it from the release first)"
RPM="dist/adminpanel-${V}-1.noarch.rpm"        # 7.8.0: published to the dnf repository beside the APT one
if [ ! -s "$RPM" ]; then
    echo "::warning::$RPM is not in this release, so only the APT repository is published (the dnf repository is left as it is)"
    RPM=""
fi
: "${APT_SIGNING_KEY:?the APT_SIGNING_KEY secret is not set in the apt-publish environment}"
: "${APT_DEPLOY_KEY:?the APT_DEPLOY_KEY secret is not set in the apt-publish environment}"
: "${APT_SIGNER:?the APT_SIGNER variable (the fingerprint of the signing subkey) is not set in the apt-publish environment}"
URL="${APT_REPO_URL:-git@github.com:kofas3690/apt.git}"

W="$(mktemp -d)"; chmod 700 "$W"
cleanup() { [ -f "$W/pass" ] && shred -u "$W/pass" 2>/dev/null; [ -f "$W/deploy" ] && shred -u "$W/deploy" 2>/dev/null; rm -rf "$W"; }
trap cleanup EXIT
export GNUPGHOME="$W/gnupg"; mkdir -m 700 "$GNUPGHOME"
printf '%s\n' "$APT_SIGNING_KEY" | gpg --batch --quiet --import 2>/dev/null || die "APT_SIGNING_KEY is not a key gpg can import"
# the main key's secret part must be missing here ("sec#"): only the subkey may be on GitHub
if gpg --batch --with-colons --list-secret-keys | awk -F: '$1=="sec" && $15!="#"{found=1} END{exit !found}'; then
    die "APT_SIGNING_KEY holds the MAIN key's secret part. Remove that secret from GitHub now and export only the subkey: gpg --armor --export-secret-subkeys SUBKEY!"
fi
printf '%s' "${APT_SIGNING_PASSPHRASE:-}" > "$W/pass"; chmod 600 "$W/pass"
FPR="$(gpg --batch --with-colons --list-keys "$APT_SIGNER" | awk -F: '$1=="pub"{p=1} p&&$1=="fpr"{print $10; exit}')"
[ -n "$FPR" ] || die "no key with the subkey $APT_SIGNER in APT_SIGNING_KEY"

# the APT repository, over SSH with its own key and GitHub's published host key only
case "$URL" in
    git@github.com:*)
        printf '%s\n' "$APT_DEPLOY_KEY" > "$W/deploy"; chmod 600 "$W/deploy"
        echo "github.com ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIOMqqnkVzrm0SdG6UOoqKLsabgH5C9okWi0dh2l9GKJl" > "$W/known_hosts"
        export GIT_SSH_COMMAND="ssh -F /dev/null -i $W/deploy -o IdentitiesOnly=yes -o IdentityAgent=none -o UserKnownHostsFile=$W/known_hosts -o StrictHostKeyChecking=yes -o BatchMode=yes"
        ;;
esac
git clone --quiet "$URL" "$W/apt" || die "could not clone the APT repository ($URL): is the deploy key added there, with write access?"
git config user.name >/dev/null || git config user.name "Kofi"
git config user.email >/dev/null || git config user.email "kofas3690@gmail.com"
APT_KEY="$FPR" APT_SIGNER="$APT_SIGNER" APT_PASSPHRASE_FILE="$W/pass" APT_REPO="$W/apt" bash tools/apt-publish.sh --push "$DEB" ${RPM:+"$RPM"}
