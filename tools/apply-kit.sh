#!/usr/bin/env bash
# Apply an update kit in one command (6.60.2). Run it inside the repo:
#
#   tools/apply-kit.sh ~/adminpanel-6.61.0-only.tar.gz SHA256
#   tools/apply-kit.sh KIT1 SHA1 KIT2 SHA2 ...       several kits, oldest first; stops at the first that fails
#   tools/apply-kit.sh --release KIT SHA              then release each one with tools/release.sh (it asks each time)
#
# For each kit, before anything changes:
#   * the file's sha256 must be the one given (copy it from the message the kit came with);
#   * the archive may hold only plain files and folders inside adminpanel-X-only/: no absolute paths, no "..", no
#     links, and it must have apply-X.sh, finish-X.sh and a patch;
#   * the repo must be at the version the kit needs (a kit already applied is passed over, so running it again after a
#     failure is safe).
# Then it unpacks the kit into a fresh folder of its own (~/.cache/adminpanel-kits) and runs apply-X.sh, which applies
# the patch, makes the "Docs for X" commit and builds the package. It never pushes, tags or releases unless --release.
set -euo pipefail
cd "$(git rev-parse --show-toplevel 2>/dev/null)" || { echo "Run this inside the AdminPanel repo." >&2; exit 1; }
REPO="$PWD"
RELEASE=0
args=()
for a in "$@"; do
    case "$a" in
        --release) RELEASE=1 ;;
        -h|--help) sed -n '2,16p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
        -*) echo "Unknown option $a (see tools/apply-kit.sh --help)" >&2; exit 2 ;;
        *) args+=("$a") ;;
    esac
done
[ ${#args[@]} -gt 0 ] && [ $(( ${#args[@]} % 2 )) -eq 0 ] || { echo "Give each kit with its sha256: tools/apply-kit.sh KIT.tar.gz SHA256 [KIT SHA ...]" >&2; exit 2; }
stop() { printf '\nSTOPPED: %s\n' "$1" >&2; [ -n "${2:-}" ] && printf '%s\n' "$2" >&2; exit 1; }
CACHE="${XDG_CACHE_HOME:-$HOME/.cache}/adminpanel-kits"

for ((k = 0; k < ${#args[@]}; k += 2)); do
    kit="${args[k]}"; want="$(printf '%s' "${args[k+1]}" | tr 'A-F' 'a-f')"
    name="$(basename "$kit")"
    printf '\n==> %s\n' "$name"
    [[ "$name" =~ ^adminpanel-([0-9]+\.[0-9]+\.[0-9]+)-only\.tar\.gz$ ]] || stop "$name is not named like adminpanel-6.61.0-only.tar.gz."
    V="${BASH_REMATCH[1]}"; D="adminpanel-$V-only"
    [ -f "$kit" ] || stop "$kit does not exist."
    [[ "$want" =~ ^[0-9a-f]{64}$ ]] || stop "\"${args[k+1]}\" is not a sha256 (64 letters and digits). Copy it from the message the kit came with."
    got="$(sha256sum "$kit" | cut -d' ' -f1)"
    [ "$got" = "$want" ] || stop "$name is not the kit that was sent: its sha256 is $got, not $want." "Do not use this file. Copy the kit again (or check you copied the right sha256)."
    echo "sha256 matches."

    # the archive: only plain files and folders, all inside $D/
    mapfile -t names < <(tar -tzf "$kit" 2>/dev/null) || true
    mapfile -t long < <(tar -tvzf "$kit" 2>/dev/null) || true
    [ ${#names[@]} -gt 0 ] && [ ${#names[@]} -eq ${#long[@]} ] || stop "$name is not a readable .tar.gz."
    n=${#names[@]}; have_apply=0; have_finish=0; have_patch=0
    for ((e = 0; e < n; e++)); do
        path="${names[e]}"; type="${long[e]:0:1}"
        [ "$type" = "-" ] || [ "$type" = "d" ] || stop "$name holds something that is not a plain file or folder: $path"
        case "$path" in
            /*|*..*) stop "$name holds a path that leaves its folder: $path" ;;
            "$D/"|"$D/"*) ;;
            *) stop "$name holds $path, outside $D/" ;;
        esac
        case "$path" in
            "$D/apply-$V.sh") have_apply=1 ;;
            "$D/finish-$V.sh") have_finish=1 ;;
            "$D/"[0-9][0-9][0-9][0-9]-*.patch) have_patch=1 ;;
        esac
    done
    [ "$n" -le 20 ] || stop "$name holds $n entries; a kit has only a few."
    [ $have_apply = 1 ] && [ $have_finish = 1 ] && [ $have_patch = 1 ] || stop "$name is missing apply-$V.sh, finish-$V.sh or its patch."

    # the version: what the kit needs, and where the repo is
    needs="$(tar -xOzf "$kit" "$D/apply-$V.sh" | sed -n -E '/\[ "\$cur" = "[0-9]+\.[0-9]+\.[0-9]+" \]/{s/.*\[ "\$cur" = "([0-9]+\.[0-9]+\.[0-9]+)" \].*/\1/p;q}')" || true
    [ -n "$needs" ] || stop "apply-$V.sh does not say which version it needs."
    cur="$(tr -d '[:space:]' < packaging/VERSION)"
    newest="$(printf '%s\n%s\n' "$cur" "$V" | sort -V | tail -1)"
    if [ "$newest" = "$cur" ] && grep -q "^## v$V" RELEASE_NOTES.md && [ "$(git log --format=%s | grep -cx "Docs for $V" || true)" -gt 0 ]; then
        echo "$V is already applied (the repo is at $cur); passed over."
        # 6.63.1: with --release, the newest one is released if it is not yet (tools/release.sh says so when it is)
        if [ "$RELEASE" = 1 ] && [ "$V" = "$cur" ]; then
            bash tools/release.sh || stop "releasing $V stopped. Fix what it says, then run: tools/release.sh"
        fi
        continue
    fi
    [ "$cur" = "$needs" ] || stop "$name needs the repo at $needs, but it is at $cur." "$( [ "$(printf '%s\n%s\n' "$cur" "$needs" | sort -V | head -1)" = "$cur" ] && echo "Apply the kits in between first (oldest first)." || echo "This kit is older than the repo; it is not needed.")"
    [ -z "$(git status --porcelain --untracked-files=no)" ] || stop "there are changes that are not committed:" "$(git status --short --untracked-files=no)"
    [ ! -d "$(git rev-parse --git-path rebase-apply)" ] || stop "a git am is still in progress from an earlier try." "Put the repo back with: git am --abort   then run this again."

    # unpack into a fresh folder of its own, then apply
    mkdir -p "$CACHE"
    dest="$CACHE/$V-${got:0:12}"
    rm -rf "$dest"; mkdir -p "$dest"
    tar -xzf "$kit" -C "$dest" --no-same-owner
    echo "Unpacked into $dest"
    if ! bash "$dest/$D/apply-$V.sh"; then
        if [ -d "$(git rev-parse --git-path rebase-apply)" ]; then
            stop "the patch for $V did not apply." "Put the repo back with: git am --abort   (nothing was committed), then send me the output above."
        fi
        stop "applying $V failed (the output above says where)." "Send me the output above. Run this again after fixing it: a kit already applied is passed over."
    fi
    [ "$(tr -d '[:space:]' < packaging/VERSION)" = "$V" ] || stop "after applying, packaging/VERSION is not $V."
    echo "Applied $V."
    if [ "$RELEASE" = 1 ]; then
        bash tools/release.sh || stop "releasing $V stopped. Fix what it says, then run: tools/release.sh" "Then apply the remaining kits."
    fi
done
printf '\nDone. The repo is at %s.\n' "$(tr -d '[:space:]' < packaging/VERSION)"
[ "$RELEASE" = 1 ] || echo "Release it when ready: tools/release.sh"
