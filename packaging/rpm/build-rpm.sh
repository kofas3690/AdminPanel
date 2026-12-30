#!/bin/bash
# Builds dist/adminpanel-<version>-1.noarch.rpm for Fedora and the RHEL family (7.2.0).
#   packaging/rpm/build-rpm.sh [path/to/adminpanel_<version>_all.deb] [output-dir]
#
# The .rpm holds exactly the files of the .deb: this script builds the .deb with packaging/build.sh (unchanged, so the
# .deb is never affected by the .rpm) unless one is given, unpacks it, and packs the same files with Fedora's package
# names and its own install scripts (packaging/rpm/post.sh, preun.sh, postun.sh). Needs rpmbuild (Ubuntu and Debian:
# sudo apt install rpm; Fedora: sudo dnf install rpm-build) and dpkg-deb (Fedora: sudo dnf install dpkg).
set -euo pipefail

HERE=$(cd "$(dirname "$0")" && pwd)
PKGDIR=$(cd "$HERE/.." && pwd)
ROOT=$(cd "$PKGDIR/.." && pwd)
VERSION=$(cat "$PKGDIR/VERSION")
DEB="${1:-}"
OUT="${2:-$ROOT/dist}"

die() { echo "ERROR: $*" >&2; exit 1; }
say() { echo "==> $*"; }

command -v rpmbuild >/dev/null || die "rpmbuild is required (Ubuntu and Debian: sudo apt install rpm; Fedora: sudo dnf install rpm-build)"
command -v dpkg-deb >/dev/null || die "dpkg-deb is required to unpack the .deb (Fedora: sudo dnf install dpkg)"
[[ "$VERSION" =~ ^[0-9][0-9.]*$ ]] || die "the version $VERSION cannot be an .rpm version"

WORK=$(mktemp -d); trap 'rm -rf "$WORK"' EXIT
if [ -z "$DEB" ]; then
    say "Building the .deb first (the .rpm holds the same files)"
    bash "$PKGDIR/build.sh" "$VERSION" "$WORK/deb" >/dev/null
    DEB="$WORK/deb/adminpanel_${VERSION}_all.deb"
fi
[ -f "$DEB" ] || die "no .deb at $DEB"
[ "$(dpkg-deb -f "$DEB" Version)" = "$VERSION" ] || die "$DEB is not version $VERSION"

say "Unpacking the .deb"
TREE="$WORK/tree"
dpkg-deb -x "$DEB" "$TREE"
rm -rf "$TREE/etc/update-motd.d"          # Debian's login messages; Fedora does not use them
rm -rf "$TREE/etc/apt"                    # 7.9.6: apt's update stamp hook
rm -rf "$TREE/etc/needrestart"            # 7.9.60: Debian's needrestart (Fedora has none)
[ -z "$(find "$TREE" -name '*.pyc' -o -name __pycache__ -o -name users.json -o -name '*.key' | head -1)" ] || die "the .deb holds files that must never be shipped"

say "Writing the spec"
# Fedora's names for what the .deb Depends on, Recommends and Suggests. AlmaLinux and Rocky Linux 10 have them too
# (fail2ban and some optional ones come from EPEL there); version 9 has Python 3.9, too old, and is refused by dnf.
# 7.9.3: the RHEL family 9 keeps Python 3.9 as python3 (its own tools need it) and has 3.11 and 3.12 beside it
REQUIRES="(python3 >= 3.10 or python3.11 or python3.12), python3-pyyaml, nginx, openssl, sudo, curl, iproute, util-linux, systemd, openssh-clients, openssh-server, rsync, shadow-utils, procps-ng, kmod, rpm, dnf, tar, e2fsprogs, iputils, bind-utils, cronie, smartmontools, policycoreutils"
RECOMMENDS="(dnf5-plugins or dnf-plugins-core), fail2ban, firewalld, policycoreutils-python-utils, audit, certbot, python3-certbot-nginx, cifs-utils, nfs-utils, parted, lvm2, xfsprogs, mdadm, cryptsetup, iscsi-initiator-utils, wireguard-tools, systemd-networkd, NetworkManager, device-mapper-multipath, targetcli, dmidecode, chrony, logrotate, earlyoom, tmux, git, (fedora-logos if fedora-release-common), (almalinux-logos if almalinux-release), (rocky-logos if rocky-release), (redhat-logos if redhat-release), (centos-logos if centos-stream-release)"     # 7.9.5: each system's own logo package by name (7.9.10: RHEL and CentOS Stream too; AWS's RHEL image has only redhat-logos-httpd); "system-logos" (7.9.4) could also be met by generic-logos
SUGGESTS="moby-engine, docker-compose, podman, mariadb, postgresql, squid, msmtp"
SPEC="$WORK/adminpanel.spec"
{
    cat <<SPEC
Name:           adminpanel
Version:        $VERSION
Release:        1
Summary:        Web administration panel for Linux servers
License:        MIT
URL:            https://github.com/kofas3690/AdminPanel
BuildArch:      noarch
AutoReqProv:    no
Requires:       $REQUIRES
Recommends:     $RECOMMENDS
Suggests:       $SUGGESTS
%global __os_install_post %{nil}
%global debug_package %{nil}
%define _build_id_links none

%description
A browser-based control panel: system overview, services, logs, containers,
backups, accounts, storage and networking, a file manager and a terminal.
Privileged actions run through small root helpers with strict validation.
On Fedora and the RHEL family the pages arrive one area at a time; pages
that do not work there yet are hidden. After installing, run:
sudo adminpanel-setup

%install
cp -a "$TREE/." "%{buildroot}/"

%post -p /bin/sh
SPEC
    cat "$HERE/post.sh"
    printf '\n%%preun -p /bin/sh\n'
    cat "$HERE/preun.sh"
    printf '\n%%postun -p /bin/sh\n'
    cat "$HERE/postun.sh"
    printf '\n%%files\n'
    # the folders the package owns, then every file; the log rotation file is a setting the administrator may change
    for d in /opt/adminpanel /opt/adminpanel/static /usr/share/adminpanel /usr/share/doc/adminpanel /usr/lib/adminpanel-bridge; do
        echo "%dir $d"
    done
    (cd "$TREE" && find opt/adminpanel/static usr/share/adminpanel -mindepth 1 -type d | sort | sed 's|^|%dir /|')
    (cd "$TREE" && find . \( -type f -o -type l \) | sed 's|^\.||' | sort | while read -r f; do
        case "$f" in
            /etc/logrotate.d/*) echo "%config(noreplace) $f" ;;
            *) echo "$f" ;;
        esac
    done)
    printf '\n%%changelog\n* %s Kofi <kofas3690@gmail.com> - %s-1\n- See /usr/share/adminpanel/RELEASE_NOTES.md\n' "$(LC_ALL=C date '+%a %b %d %Y')" "$VERSION"
} > "$SPEC"

say "Building the .rpm"
mkdir -p "$OUT"
rpmbuild --quiet -bb "$SPEC" --define "_topdir $WORK/rpm" --define "_rpmdir $WORK/out" --define "_binary_payload w9.xzdio" >/dev/null
RPM=$(find "$WORK/out" -name "adminpanel-$VERSION-1.noarch.rpm" | head -1)
[ -n "$RPM" ] || die "rpmbuild made no package"
cp "$RPM" "$OUT/"
RPM="$OUT/$(basename "$RPM")"
( cd "$OUT" && sha256sum "$(basename "$RPM")" > "$(basename "$RPM").sha256" )
echo
rpm -qpi "$RPM" 2>/dev/null | sed -n '1,4p'
echo "Built: $RPM ($(du -h "$RPM" | cut -f1)), $(rpm -qpl "$RPM" 2>/dev/null | wc -l) files"
cat "$RPM.sha256"
