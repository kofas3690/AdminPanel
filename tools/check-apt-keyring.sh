#!/usr/bin/env bash
# Checks the APT repository's public key that the package carries (7.2.1):
#   tools/check-apt-keyring.sh [packaging/files/usr/share/adminpanel/apt-keyring.gpg]
# It must hold one public key and no secret part, and that key must have a signing subkey that is not expired or
# revoked (GitHub's release workflow signs with it). Prints the fingerprints; exits 1 on any problem. Only reads.
set -euo pipefail
F="${1:-packaging/files/usr/share/adminpanel/apt-keyring.gpg}"
command -v gpg >/dev/null || { echo "ERROR gpg is not installed (sudo apt install gnupg)"; exit 1; }
[ -s "$F" ] || { echo "ERROR $F is missing: make the signing subkey and export the public key (docs/RELEASING.md, tools/ci-setup.sh)"; exit 1; }
H="$(mktemp -d)"; trap 'rm -rf "$H"' EXIT
export GNUPGHOME="$H"
if gpg --batch --list-packets "$F" 2>/dev/null | grep -qiE '^:secret (sub )?key packet'; then
    echo "ERROR $F holds a SECRET key. Never ship it: export only the public key (gpg --export FINGERPRINT > $F)"; exit 1
fi
cols="$(gpg --batch --with-colons --show-keys "$F" 2>/dev/null)" || { echo "ERROR $F is not an OpenPGP key"; exit 1; }
[ "$(printf '%s\n' "$cols" | grep -c '^pub:')" = 1 ] || { echo "ERROR $F should hold exactly one key"; exit 1; }
primary="$(printf '%s\n' "$cols" | awk -F: '$1=="pub"{p=1} p&&$1=="fpr"{print $10; exit}')"
signing="$(printf '%s\n' "$cols" | awk -F: '$1=="sub"{ok=($2!="e"&&$2!="r"&&$12~/s/); next} $1=="fpr"&&ok{print $10; ok=0}')"
[ -n "$signing" ] || { echo "ERROR the key $primary has no signing subkey that is valid (make one: docs/RELEASING.md)"; exit 1; }
echo "OK primary $primary"
for s in $signing; do echo "OK signing subkey $s"; done
