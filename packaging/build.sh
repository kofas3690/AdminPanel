#!/bin/bash
# Builds dist/adminpanel_<version>_all.deb from this repository.
#   packaging/build.sh [version] [output-dir]
set -euo pipefail

HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/.." && pwd)
VERSION="${1:-$(cat "$HERE/VERSION" 2>/dev/null || echo 0.9.0)}"
OUT="${2:-$ROOT/dist}"
MAINT="${MAINTAINER:-Admin Panel <admin@localhost>}"
FILES="$HERE/files"
LIVE="$HERE/live"

die() { echo "ERROR: $*" >&2; exit 1; }
say() { echo "==> $*"; }

[[ "$VERSION" =~ ^[0-9][A-Za-z0-9.+~-]*$ ]] || die "invalid version: $VERSION"
command -v dpkg-deb >/dev/null || die "dpkg-deb is required. Build this on Ubuntu or Debian."

MODULES=(paths binstore recyclebin gitrepo gitsignin deployer deploys mobilefiles replacer comparer sharelink archiver updateall storeinstalled containerversions panelcert dockerhub mobilehub meters vpnpanels panelport mobilesignin mobilecert mobilepanelport servicemem diskforecast weeklyreport mobileweekly ctrmetrics uptime uptimemaint mobileuptime mobilejournal mobilehangguard hangguard updatemaint firstrun mobilefirstrun selinuxpage containerhistory osfamily dnfquery mobileoffsite offsite dockerclean mobilecbackups phonepower cbackups autoupdate lsiocatalog containerhealth apptemplates vpnports imageupdates containericons aptbusy clockhealth distrologo presetsadmin presetsphone backupphone freespace paneladmin roles auditview ipallow mobile mobileapi mobileevents mobilemetrics mobilebackups mobilerestore mobilemaint mobileapprovals mobilepresets mobilefreespace mobilevpn mobilepackages vpnhealth mobilepush mobilewake updatecheck termsnips mobiledisks mobileaptbusy mobileselfupdate mobilefleetsched mobileclock mobiledistro mobiletemp mobileaudit mobileunits mobilecontainers mobilestacks mobiletemplates power schedule backupcheck signin_hooks signinnotice mailer chatalerts fsusage alerts metrics hardware logins backup processes smart cron clock certs reboot kernel sudolog packages diskusage shares containers blocked listening startup autoupdates swap seccheck authkeys logclean websites certrenew weblogs hosts compose databases images volumes dnetworks nettools aging sysctl sshdconf app auth audit store system services logs updates firewall users terminal storage storage_admin fs network security journal units userunits create_user enroll_2fa sshkeys loginlock fleet actions bridge remote)
HELPERS=(apt ufw users net disk userunits units backup proc smart cron time certs du share docker f2b ports autoupd swap audit sshkeys logclean nginx certbot weblogs hosts compose databases images volumes dnetworks stacks vpnports schedule aging sysctl sshd presets freespace dockerclean offsite selinux hangguard panelport)

say "Checking the source files"
for m in "${MODULES[@]}"; do [ -f "$ROOT/$m.py" ] || die "missing $m.py in $ROOT"; done
python3 - "$ROOT" "${MODULES[*]}" <<'PY'
import ast, sys
from pathlib import Path
root, mods = Path(sys.argv[1]), set(sys.argv[2].split())
problems = []
for m in sorted(mods):
    try:
        tree = ast.parse((root / f"{m}.py").read_text())
    except SyntaxError as e:
        sys.exit(f"{m}.py has a syntax error: {e}")
    for n in ast.walk(tree):
        names = []
        if isinstance(n, ast.ImportFrom) and n.module and n.level == 0:
            names = [n.module.split(".")[0]]
        elif isinstance(n, ast.Import):
            names = [a.name.split(".")[0] for a in n.names]
        for x in names:
            if (root / f"{x}.py").is_file() and x not in mods:
                problems.append(f"{m}.py imports {x}.py, which is not in the package list")
if problems:
    sys.exit("\n".join(sorted(set(problems))))
print("Python modules OK")
PY
for f in login.html index.html app.css editor.css theme.js shell.js page/editor.js page/files.js page/vpn.js page/vpneasy.js vendor/xterm.js vendor/xterm.css vendor/addon-fit.js; do
    [ -f "$ROOT/static/$f" ] || die "missing static/$f"
done
for h in "${HELPERS[@]}"; do
    p="$LIVE/sbin/adminpanel-$h"
    [ -f "$p" ] || die "missing $p. Run packaging/collect.sh on your working machine first."
    first=$(head -n 1 "$p")
    if [ "$h" = apt ]; then
        case "$first" in
            '#!/bin/sh'*|'#!/bin/bash'*) ;;
            *) die "$p should start with a shell interpreter line (found: $first)" ;;
        esac
        sh -n "$p" || die "$p has a syntax error"
    else
        [ "$first" = '#!/usr/bin/python3 -I' ] || die "$p should start with #!/usr/bin/python3 -I (found: $first)"
        python3 -c "import ast,sys; ast.parse(open(sys.argv[1]).read())" "$p" || die "$p has a syntax error"
    fi
done
# The sudo rules are checked with visudo, which any user may run on a file (6.57.2). It lives in /usr/sbin, which is not
# on a normal user's PATH on Debian, so look there too. Never ask for a password: the build must not stop and wait
# for one (it used to fall back to `sudo visudo`, which waited silently for a password). sudo is used only with -n,
# when it needs no password; otherwise the check is left to tools/release-check.sh with a note.
VISUDO="$(command -v visudo || true)"
[ -z "$VISUDO" ] && [ -x /usr/sbin/visudo ] && VISUDO=/usr/sbin/visudo
if [ -z "$VISUDO" ]; then
    echo "NOTE: visudo is not installed here (it comes with sudo), so the sudo rules were not checked"
else
    unchecked=0
    for f in "$FILES"/usr/share/adminpanel/sudoers/*; do
        [ -f "$f" ] || continue
        r="$("$VISUDO" -cf "$f" 2>&1)" && continue
        if echo "$r" | grep -qiE "syntax error|parse error|near line"; then die "invalid sudo rule: $f
$r"; fi
        # visudo could not run as this user (not a mistake in the file): use sudo only if it needs no password
        if sudo -n true >/dev/null 2>&1 </dev/null; then
            sudo -n "$VISUDO" -cf "$f" >/dev/null 2>&1 </dev/null || die "invalid sudo rule: $f"
        else
            echo "NOTE: could not check $(basename "$f") as $(id -un) ($r); tools/release-check.sh checks it"
            unchecked=1
        fi
    done
    if [ "$unchecked" = 0 ]; then echo "sudo rules OK"; fi
fi

say "Staging the package"
STAGE=$(mktemp -d); trap 'rm -rf "$STAGE"' EXIT
PKG="$STAGE/adminpanel_${VERSION}_all"
mkdir -p "$PKG/DEBIAN" "$PKG/opt/adminpanel" "$PKG/usr/local/sbin" "$PKG/usr/sbin" \
         "$PKG/usr/lib/systemd/system" "$PKG/usr/share/adminpanel" "$PKG/usr/share/doc/adminpanel" "$PKG/usr/lib/adminpanel-bridge"

for m in "${MODULES[@]}"; do install -m 644 "$ROOT/$m.py" "$PKG/opt/adminpanel/$m.py"; done
# The bridge runs as another account (adminpanel-remote), which cannot enter /opt/adminpanel (private to
# the panel). Its code lives in a root-owned folder instead: the panel account cannot change it either.
for m in bridge actions clockhealth; do install -m 644 "$ROOT/$m.py" "$PKG/usr/lib/adminpanel-bridge/$m.py"; done
echo "$VERSION" > "$PKG/usr/lib/adminpanel-bridge/VERSION"; chmod 644 "$PKG/usr/lib/adminpanel-bridge/VERSION"
cp -a "$ROOT/static" "$PKG/opt/adminpanel/static"
find "$PKG/opt/adminpanel/static" \( -name '*.bak' -o -name '*~' -o -name '.DS_Store' \) -delete
find "$PKG/opt/adminpanel/static" -type d -exec chmod 755 {} +
find "$PKG/opt/adminpanel/static" -type f -exec chmod 644 {} +
echo "$VERSION" > "$PKG/opt/adminpanel/VERSION"; chmod 644 "$PKG/opt/adminpanel/VERSION"

for h in "${HELPERS[@]}"; do install -m 755 "$LIVE/sbin/adminpanel-$h" "$PKG/usr/local/sbin/adminpanel-$h"; done

# On systems where systemd-networkd is not the network manager, refuse to apply network changes.
python3 - "$PKG/usr/local/sbin/adminpanel-net" <<'PY'
import sys
from pathlib import Path
p = Path(sys.argv[1]); s = p.read_text()
anchor = '    need(isinstance(incoming.get("items" if scope == "network" else "wireguard"), dict), "invalid state")\n'
guard = anchor + ('    need(run("systemctl", "is-active", "systemd-networkd").stdout.strip() == "active",\n'
                  '         "systemd-networkd is not the active network manager on this system, so the panel cannot change network settings here")\n')
if 'is-active", "systemd-networkd"' in s:
    print("networkd guard already present")
elif s.count(anchor) == 1:
    p.write_text(s.replace(anchor, guard)); print("added the networkd guard")
else:
    sys.exit("ERROR: could not add the networkd guard (the adminpanel-net helper differs from what the build expects)")
PY

install -m 755 "$FILES/usr/sbin/adminpanel-setup" "$PKG/usr/sbin/adminpanel-setup"
install -m 755 "$FILES/usr/sbin/adminpanel-selfcheck" "$PKG/usr/sbin/adminpanel-selfcheck"
install -m 644 "$FILES"/usr/lib/systemd/system/*.service "$FILES"/usr/lib/systemd/system/*.timer "$PKG/usr/lib/systemd/system/"
cp -a "$FILES/usr/share/adminpanel/." "$PKG/usr/share/adminpanel/"
if [ -f "$LIVE/requirements.lock" ]; then install -m 644 "$LIVE/requirements.lock" "$PKG/usr/share/adminpanel/requirements.lock"
else echo "NOTE: no packaging/live/requirements.lock. The newest compatible packages will be installed."; fi
find "$PKG/usr/share/adminpanel" -type d -exec chmod 755 {} +
find "$PKG/usr/share/adminpanel" -type f -exec chmod 644 {} +
install -m 644 "$FILES/usr/share/doc/adminpanel/README.md" "$PKG/usr/share/doc/adminpanel/README.md"
install -m 644 "$ROOT/RELEASE_NOTES.md" "$PKG/usr/share/adminpanel/RELEASE_NOTES.md"      # Software updates shows this version's notes (6.59.0); not under /usr/share/doc, which minimal images leave out
install -D -m 644 "$FILES/etc/logrotate.d/adminpanel" "$PKG/etc/logrotate.d/adminpanel"
install -D -m 755 "$FILES/etc/update-motd.d/90-adminpanel" "$PKG/etc/update-motd.d/90-adminpanel"
install -D -m 644 "$FILES/etc/apt/apt.conf.d/15adminpanel-update-stamp" "$PKG/etc/apt/apt.conf.d/15adminpanel-update-stamp"   # 7.9.6
install -D -m 644 "$FILES/etc/needrestart/conf.d/adminpanel.conf" "$PKG/etc/needrestart/conf.d/adminpanel.conf"   # 7.9.60: needrestart leaves the panel alone

say "Checking that no secrets or build leftovers are inside"
leak=$(find "$PKG" \( -name users.json -o -name panel.db -o -name 'panel.db-*' -o -name audit.log -o -name ssh_known_hosts \
        -o -name '*.key' -o -name '*.pem' -o -name .venv -o -name __pycache__ -o -name '*.pyc' -o -name .git \) | head)
[ -z "$leak" ] || die "the package would contain files that must never be shipped:
$leak"

SIZE=$(du -sk --exclude=DEBIAN "$PKG" | cut -f1)
cat > "$PKG/DEBIAN/control" <<CTRL
Package: adminpanel
Version: $VERSION
Section: admin
Priority: optional
Architecture: all
Maintainer: $MAINT
Installed-Size: $SIZE
Depends: python3 (>= 3.10), python3-venv, python3-yaml, nginx, openssl, sudo, curl, iproute2, util-linux, systemd, openssh-client, openssh-server, openssh-sftp-server, rsync, systemd-sysv, adduser, passwd, procps, kmod, apt, dpkg, tar, e2fsprogs, iputils-ping, iputils-tracepath, bind9-dnsutils | dnsutils, cron | cron-daemon, ufw, fail2ban, smartmontools, unattended-upgrades
Recommends: certbot, python3-certbot-nginx, cifs-utils, nfs-common, parted, lvm2, xfsprogs, mdadm, cryptsetup, open-iscsi, wireguard-tools, multipath-tools, targetcli-fb, dmidecode, util-linux-extra, chrony | systemd-timesyncd, earlyoom, tmux, git
Suggests: docker.io | podman, docker-compose-v2 | docker-compose-plugin, mariadb-client | mysql-client, postgresql-client, squid, msmtp-mta | mail-transport-agent, desktop-base
Description: Web administration panel for Ubuntu and Debian servers
 A browser-based control panel: system overview, services, logs, software
 updates, firewall, accounts, storage (partitions, LVM, RAID, encryption,
 iSCSI), networking (interfaces, VLAN, bridges, bonds, VPN, proxy), a file
 manager and a terminal. Privileged actions run through small root helpers
 with strict validation. After installing, run: sudo adminpanel-setup
CTRL
printf '%s\n' /etc/logrotate.d/adminpanel /etc/update-motd.d/90-adminpanel /etc/apt/apt.conf.d/15adminpanel-update-stamp /etc/needrestart/conf.d/adminpanel.conf > "$PKG/DEBIAN/conffiles"
for s in postinst prerm postrm; do install -m 755 "$HERE/debian/$s" "$PKG/DEBIAN/$s"; done

say "Building"
mkdir -p "$OUT"
dpkg-deb --root-owner-group -Zxz --build "$PKG" "$OUT" >/dev/null
DEB="$OUT/adminpanel_${VERSION}_all.deb"
( cd "$OUT" && sha256sum "adminpanel_${VERSION}_all.deb" > "adminpanel_${VERSION}_all.deb.sha256" )
echo
dpkg-deb -I "$DEB" | sed -n '1,12p'
echo
echo "Built: $DEB ($(du -h "$DEB" | cut -f1))"
cat "$DEB.sha256"
