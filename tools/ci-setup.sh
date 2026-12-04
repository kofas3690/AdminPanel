#!/usr/bin/env bash
# One-time setup for GitHub's release workflow (7.2.1). Run it on the machine that holds the APT signing key, inside
# the AdminPanel repo, with gh signed in as the repository's owner. It asks before each step, and can be run again:
# what is done already is recognised.
#
#   tools/ci-setup.sh           do the setup
#   tools/ci-setup.sh --check   only show what is set up and what is missing
#
# The steps:
#   1. a signing SUBKEY under your APT key (gpg --quick-add-key ... sign 2y), unless a valid one is there
#   2. the public key, now with that subkey, into packaging/files/usr/share/adminpanel/apt-keyring.gpg, committed here
#      (not pushed): installing the next release gives your servers the subkey, so they trust what GitHub signs
#   3. the "apt-publish" environment on GitHub: only you can approve it, only for tags vX.Y.Z
#   4. its secrets: the subkey's secret part ONLY (never the main key), the passphrase, and the subkey's fingerprint
#   5. a deploy key that can write to the APT repository only, its private half as a secret of that environment
# Nothing here pushes, tags or releases. Read docs/RELEASING.md first.
set -euo pipefail
cd "$(git rev-parse --show-toplevel 2>/dev/null)" || { echo "Run this inside the AdminPanel repo."; exit 1; }
CHECK=0
for a in "$@"; do case "$a" in --check) CHECK=1 ;; -h|--help) sed -n '2,19p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;; *) echo "unknown option $a"; exit 2 ;; esac; done
die() { echo "STOPPED: $*" >&2; exit 1; }
ask() { [ "$CHECK" = 1 ] && return 1; local a; printf '%s [y/N] ' "$1"; read -r a </dev/tty || a=n; [ "$a" = y ] || [ "$a" = Y ]; }
ENV=apt-publish
KR=packaging/files/usr/share/adminpanel/apt-keyring.gpg

command -v gh >/dev/null || die "gh is not installed (sudo apt install gh), then: gh auth login"
gh auth status >/dev/null 2>&1 || die "gh is not signed in: gh auth login"
command -v gpg >/dev/null || die "gpg is not installed"
SLUG="$(gh repo view --json nameWithOwner --jq .nameWithOwner 2>/dev/null)" || die "gh does not know this repository (is origin on GitHub?)"
APTDIR="${APT_REPO:-$HOME/apt}"
APTSLUG="${APT_REPO_SLUG:-}"
if [ -z "$APTSLUG" ] && [ -d "$APTDIR/.git" ]; then
    APTSLUG="$(git -C "$APTDIR" remote get-url origin | sed -E 's#^(git@github.com:|https://github.com/)##; s#\.git$##')"
fi
APTSLUG="${APTSLUG:-${SLUG%%/*}/apt}"
KEY="${APT_KEY:-$(git config user.email)}"
FPR="$(gpg --batch --with-colons --list-secret-keys "$KEY" 2>/dev/null | awk -F: '$1=="sec"{p=1} p&&$1=="fpr"{print $10; exit}')"
[ -n "$FPR" ] || die "no secret key \"$KEY\" on this machine. Run this where the APT signing key is (or set APT_KEY)"
gpg --batch --with-colons --list-secret-keys "$FPR" | awk -F: '$1=="sec"{exit ($15=="#")}' || die "this machine has only a stub of the main key $FPR; run this where the main key itself is"
echo "Repository: $SLUG    APT repository: $APTSLUG    APT key: $FPR"
if ! gh auth status 2>&1 | grep -q "workflow"; then
    echo "NOTE: gh may need the 'workflow' scope to push .github/workflows: gh auth refresh -s workflow (once)"
fi

# ---- 1. the signing subkey
newest_sub() { gpg --batch --with-colons --list-keys "$FPR" | awk -F: '$1=="sub"{ok=($2!="e"&&$2!="r"&&$12~/s/); next} $1=="fpr"&&ok{f=$10; ok=0} END{print f}'; }
SUB="$(newest_sub)"
if [ -n "$SUB" ]; then echo "1. Signing subkey: $SUB (there already)"
else
    echo "1. Signing subkey: missing"
    if ask "   Make a signing subkey (rsa4096, valid 2 years) under $FPR? gpg asks for the key's passphrase."; then
        gpg --quick-add-key "$FPR" rsa4096 sign 2y
        SUB="$(newest_sub)"; [ -n "$SUB" ] || die "the subkey was not made"
        echo "   Made $SUB"
    fi
fi

# ---- 2. the public key, with the subkey, in the package
if [ -n "$SUB" ]; then
    tmpk="$(mktemp)"; gpg --batch --export "$FPR" > "$tmpk"
    if [ -f "$KR" ] && cmp -s "$tmpk" "$KR"; then echo "2. The package's APT key has the subkey (there already)"
    else
        echo "2. The package's APT key: $([ -f "$KR" ] && echo "out of date" || echo "missing")"
        if ask "   Write the public key (with the subkey) to $KR and commit it here?"; then
            install -m 644 "$tmpk" "$KR"
            bash tools/check-apt-keyring.sh "$KR" || { rm -f "$tmpk"; die "the key file did not pass its check"; }
            git add "$KR" && git commit -q -m "APT key with its signing subkey" -- "$KR" && echo "   Committed (not pushed): $(git log -1 --format='%h %s')"
        fi
    fi
    rm -f "$tmpk"
fi

# ---- 3. the environment that waits for your approval
if gh api "repos/$SLUG/environments/$ENV" >/dev/null 2>&1; then
    rev="$(gh api "repos/$SLUG/environments/$ENV" --jq '[.protection_rules[]? | select(.type=="required_reviewers") | .reviewers[].reviewer.login] | join(",")')"
    echo "3. Environment $ENV: there; approvers: ${rev:-NONE}"
    [ -n "$rev" ] || echo "   WARNING: no approver, so publishing would not wait for you. Run this again to set it."
else rev=""; echo "3. Environment $ENV: missing"; fi
if [ -z "$rev" ] && ask "   Make the environment $ENV, approved by you only, for tags vX.Y.Z only?"; then
    uid="$(gh api user --jq .id)"
    gh api -X PUT "repos/$SLUG/environments/$ENV" --input - >/dev/null <<JSON || die "GitHub refused the environment. Approvals need a public repository, or a paid plan for a private one."
{"reviewers":[{"type":"User","id":$uid}],"prevent_self_review":false,"deployment_branch_policy":{"protected_branches":false,"custom_branch_policies":true}}
JSON
    gh api -X POST "repos/$SLUG/environments/$ENV/deployment-branch-policies" -f name='v*.*.*' -f type=tag >/dev/null 2>&1 || true
    echo "   Made: only you approve, only tags vX.Y.Z"
fi

# ---- 4. the subkey's secret part (only), its passphrase, its fingerprint
have_secret() { gh secret list --env "$ENV" -R "$SLUG" 2>/dev/null | awk '{print $1}' | grep -qx "$1"; }
for s in APT_SIGNING_KEY APT_SIGNING_PASSPHRASE APT_DEPLOY_KEY; do
    have_secret "$s" && echo "4. Secret $s: set" || echo "4. Secret $s: missing"
done
cur="$(gh variable get APT_SIGNER --env "$ENV" -R "$SLUG" 2>/dev/null || true)"
echo "4. Variable APT_SIGNER: ${cur:-missing}"
if [ -n "$SUB" ] && { ! have_secret APT_SIGNING_KEY || [ "$cur" != "$SUB" ]; } && ask "   Store the subkey's secret part (NOT the main key), its passphrase and its fingerprint in $ENV?"; then
    gpg --armor --export-secret-subkeys "$SUB!" | gh secret set APT_SIGNING_KEY --env "$ENV" -R "$SLUG"
    printf 'The key passphrase (empty if it has none; not shown): '; read -rs pass </dev/tty; echo
    printf '%s' "$pass" | gh secret set APT_SIGNING_PASSPHRASE --env "$ENV" -R "$SLUG"; unset pass
    gh variable set APT_SIGNER --env "$ENV" -R "$SLUG" --body "$SUB"
    echo "   Stored."
fi

# ---- 5. the deploy key for the APT repository
dk="$(gh repo deploy-key list -R "$APTSLUG" 2>/dev/null | grep -c 'AdminPanel release workflow' || true)"
echo "5. Deploy key on $APTSLUG: $([ "${dk:-0}" -gt 0 ] && echo there || echo missing)"
if { [ "${dk:-0}" = 0 ] || ! have_secret APT_DEPLOY_KEY; } && ask "   Make a deploy key that can write to $APTSLUG only, and store its private half in $ENV?"; then
    d="$(mktemp -d)"; chmod 700 "$d"
    ssh-keygen -q -t ed25519 -N '' -C 'AdminPanel release workflow' -f "$d/key"
    gh repo deploy-key add "$d/key.pub" -R "$APTSLUG" --allow-write --title 'AdminPanel release workflow' >/dev/null
    gh secret set APT_DEPLOY_KEY --env "$ENV" -R "$SLUG" < "$d/key"
    shred -u "$d/key" "$d/key.pub" 2>/dev/null || rm -f "$d/key" "$d/key.pub"; rm -rf "$d"
    echo "   Made and stored; the private half was deleted here."
fi

echo
echo "Two-step sign-in on GitHub matters now: whoever can sign in as you could approve a release."
echo "Next: push the commit above with the next release. For 7.2.1 itself: tools/release.sh --local (signed with the main"
echo "key, so servers can still check it; installing it gives them the subkey). From 7.2.2: tools/release.sh, then approve."
