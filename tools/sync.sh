#!/usr/bin/env bash
# Where does this copy stand against GitHub? (7.2.1) For moving between machines: run it first on any machine.
#
#   tools/sync.sh          show it: commits behind or ahead, changes not committed, tags not pushed, the version
#   tools/sync.sh --pull   also bring this copy up to date (fast-forward only), and the APT repository folder too
#
# It never pushes, never tags, never throws work away: a copy with changes, or one that went its own way, is left as
# it is, with what to do. Exit 0 = up to date (or brought up to date), 1 = something to look at, 2 = could not ask GitHub.
set -uo pipefail
cd "$(git rev-parse --show-toplevel 2>/dev/null)" || { echo "Run this inside the AdminPanel repo."; exit 2; }
PULL=0
for a in "$@"; do case "$a" in --pull) PULL=1 ;; -h|--help) sed -n '2,8p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;; *) echo "unknown option $a"; exit 2 ;; esac; done
say() { printf '%s\n' "$*"; }
todo=0

git fetch --quiet --tags origin 2>/dev/null || { say "Could not reach GitHub (git fetch). Check the network, then run it again."; exit 2; }
branch="$(git branch --show-current)"
V="$(tr -d '[:space:]' < packaging/VERSION 2>/dev/null)"
RV="$(git show origin/main:packaging/VERSION 2>/dev/null | tr -d '[:space:]')"
latest="$(git ls-remote --tags --refs origin 'v*' 2>/dev/null | sed 's#.*refs/tags/##' | sort -V | tail -1)"
say "This copy: $V on branch ${branch:-(none)}. GitHub: $RV on main, newest release tag ${latest:-none}."

dirty="$(git status --porcelain --untracked-files=no)"
if [ -n "$dirty" ]; then
    todo=1; say "CHANGES not committed here:"; printf '%s\n' "$dirty" | head -10 | sed 's/^/    /'
    say "    Commit them (git commit -am '...') or put them aside (git stash) before you pull or apply a kit."
fi
if [ "$branch" != main ]; then todo=1; say "NOTE: on branch \"$branch\", not main. Releases are made from main: git checkout main"; fi

behind="$(git rev-list --count HEAD..origin/main 2>/dev/null || echo 0)"
ahead="$(git rev-list --count origin/main..HEAD 2>/dev/null || echo 0)"
if [ "$behind" -gt 0 ] && [ "$ahead" -gt 0 ]; then
    todo=1
    say "WENT ITS OWN WAY: $ahead commit(s) here are not on GitHub, and GitHub has $behind this copy lacks."
    say "    Usually the same kit was applied on two machines. Compare: git log --oneline origin/main..HEAD   and   git log --oneline HEAD..origin/main"
    say "    If the commits here are that same kit (same titles), keep GitHub's: git reset --hard origin/main (this drops the ones here)."
    say "    If they are new work, keep them on top of GitHub's: git rebase origin/main"
elif [ "$ahead" -gt 0 ]; then
    todo=1
    say "AHEAD: $ahead commit(s) here are not on GitHub yet:"; git log --oneline origin/main..HEAD | head -8 | sed 's/^/    /'
    say "    A release in progress? Finish it here with tools/release.sh. Do not apply the same kit on another machine."
elif [ "$behind" -gt 0 ]; then
    if [ "$PULL" = 1 ] && [ -z "$dirty" ] && [ "$branch" = main ]; then
        git merge --quiet --ff-only origin/main && say "UPDATED: brought this copy forward by $behind commit(s), to $(tr -d '[:space:]' < packaging/VERSION)." \
            || { todo=1; say "Could not fast-forward; nothing was changed."; }
    else
        todo=1; say "BEHIND: GitHub has $behind commit(s) this copy lacks (up to $RV). Bring it up to date: tools/sync.sh --pull"
    fi
else
    say "UP TO DATE with GitHub's main."
fi

# tags made here but never pushed (a release stopped half-way)
remote_tags="$(git ls-remote --tags --refs origin 2>/dev/null | sed 's#.*refs/tags/##')"
for t in $(git tag -l 'v*'); do
    printf '%s\n' "$remote_tags" | grep -qx "$t" || { todo=1; say "TAG NOT PUSHED: $t is here but not on GitHub. Finish that release with tools/release.sh (on the machine that made it)."; }
done

# the APT repository folder, if this machine has one: GitHub's workflow publishes there too, so it falls behind
APT="${APT_REPO:-$HOME/apt}"
if [ -d "$APT/.git" ]; then
    if git -C "$APT" fetch --quiet origin 2>/dev/null; then
        ab="$(git -C "$APT" rev-list --count HEAD..@{u} 2>/dev/null || echo 0)"
        if [ "$ab" -gt 0 ]; then
            if [ "$PULL" = 1 ] && [ -z "$(git -C "$APT" status --porcelain)" ]; then
                git -C "$APT" merge --quiet --ff-only @{u} && say "APT repository folder $APT: brought forward by $ab commit(s)."
            else say "APT repository folder $APT is $ab commit(s) behind (tools/sync.sh --pull, or tools/apt-publish.sh --push brings it up to date itself)."; fi
        fi
    fi
fi
[ "$todo" = 0 ] && say "Nothing to do here." || true
exit "$todo"
