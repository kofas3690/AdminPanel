#!/usr/bin/env bash
# The build step of GitHub's release workflow (7.2.1), also runnable on any machine: inside a checkout of the tag,
# make the Python environment the tests use, run the full release check (tests, security scan, the .deb and the .rpm),
# and make sure both packages are there. It never tags, pushes or publishes.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
V="$(tr -d '[:space:]' < packaging/VERSION)"
die() { echo "::error::$*" >&2; echo "STOPPED: $*" >&2; exit 1; }
[[ "$V" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] || die "packaging/VERSION says \"$V\""
if [ -n "${GITHUB_REF_NAME:-}" ]; then
    [ "$GITHUB_REF_NAME" = "v$V" ] || die "the tag is $GITHUB_REF_NAME but packaging/VERSION says $V"
fi
if [ ! -x .venv/bin/python ]; then
    python3 -m venv .venv
    # the exact versions servers install (the lock), and the pinned test tools (the web test client among them)
    req=packaging/live/requirements.lock; [ -f "$req" ] || req=packaging/files/usr/share/adminpanel/requirements.txt
    .venv/bin/pip install -q --disable-pip-version-check -r "$req" -r tools/test-requirements.txt
fi
export VIRTUAL_ENV="$PWD/.venv" PATH="$PWD/.venv/bin:$PATH"
bash tools/release-check.sh || die "the release check failed (its FAIL lines are above)"
for f in "dist/adminpanel_${V}_all.deb" "dist/adminpanel-${V}-1.noarch.rpm"; do
    [ -s "$f" ] || die "$f was not built"
done
( cd dist && sha256sum "adminpanel_${V}_all.deb" "adminpanel-${V}-1.noarch.rpm" )
