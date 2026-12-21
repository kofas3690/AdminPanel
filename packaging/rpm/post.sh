#!/bin/sh
# %post of the adminpanel .rpm (7.2.0), for Fedora and the RHEL family. $1 is 1 on install, 2 or more on upgrade.
# The same steps as the .deb's postinst (packaging/debian/postinst, kept in step with it), with Fedora's commands.
set -e
APP=/opt/adminpanel
SHARE=/usr/share/adminpanel

fail() { echo "adminpanel: $*" >&2; exit 1; }

# 7.9.3: the panel needs Python 3.10 or newer. AlmaLinux and Rocky Linux 9 keep 3.9 as python3, because their own
#        tools (dnf, semanage, firewalld) are built for it, and offer python3.11 or python3.12 beside it. Use the
#        system's python3 when it is new enough (Fedora), else the newest python3.X; never change what python3 means.
newer() { "$1" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)' 2>/dev/null; }
PY=
for c in /usr/bin/python3 $(ls /usr/bin/python3.[0-9]* 2>/dev/null | grep -E '/python3\.[0-9]+$' | sort -t. -k2 -nr); do
    if [ -x "$c" ] && newer "$c"; then PY=$c; break; fi
done
[ -n "$PY" ] || fail "Python 3.10 or newer is required (this system has $(python3 -V 2>&1)). On AlmaLinux or Rocky Linux 9: sudo dnf install python3.11"

# 1. the service account (no login, no password)
if ! getent passwd adminpanel >/dev/null 2>&1; then
    useradd --system --user-group --no-create-home --home-dir "$APP" --shell /sbin/nologin adminpanel
fi
if getent group systemd-journal >/dev/null 2>&1; then
    usermod -aG systemd-journal adminpanel
fi
install -d -m 755 -o root -g root /var/lib/adminpanel

# 2. the Python environment
# 7.9.3: an environment made with a Python that is now too old (python3 pointed at 3.11 for a while, then back at 3.9)
#        is made again with $PY
if [ -e "$APP/.venv" ] && ! newer "$APP/.venv/bin/python"; then
    echo "adminpanel: the Python environment uses a Python older than 3.10; making it again with $PY..."
    rm -rf "$APP/.venv"
fi
if [ ! -x "$APP/.venv/bin/python" ]; then
    echo "adminpanel: creating the Python environment ($("$PY" -V 2>&1))..."
    "$PY" -m venv "$APP/.venv" || fail "could not create a Python virtual environment with $PY"
fi
PIP="$APP/.venv/bin/pip --disable-pip-version-check --no-input -q"
: > /var/log/adminpanel-pip.log
installed=0
if [ -f "$SHARE/requirements.lock" ]; then
    if $PIP install -r "$SHARE/requirements.lock" >>/var/log/adminpanel-pip.log 2>&1; then installed=1; fi
fi
if [ "$installed" = 0 ]; then
    $PIP install -r "$SHARE/requirements.txt" >>/var/log/adminpanel-pip.log 2>&1 || {
        tail -n 15 /var/log/adminpanel-pip.log >&2
        fail "installing the Python packages failed (see /var/log/adminpanel-pip.log). The system needs internet access and, on unusual CPU types, a compiler (sudo dnf install gcc python3-devel libffi-devel)."
    }
fi

# 3. the data folder, and ownership. The program files belong to root, so a flaw in the panel
#    cannot rewrite the panel's own code; the panel account can write only in $APP/data.
install -d -m 700 -o adminpanel -g adminpanel "$APP/data"
#    upgrade from 1.2.x or older: what the panel saved used to sit next to the program files
MIGRATED=
for f in users.json panel.db panel.db-wal panel.db-shm audit.log; do
    if [ -f "$APP/$f" ] && [ ! -e "$APP/data/$f" ]; then
        if [ -z "$MIGRATED" ] && [ -d /run/systemd/system ]; then systemctl stop adminpanel.service || true; fi
        MIGRATED=1
        mv "$APP/$f" "$APP/data/$f"
    fi
done
chattr -a "$APP/data/audit.log" 2>/dev/null || true     # append-only files refuse chown and chmod
"$APP/.venv/bin/python" -m compileall -q -x '/(\.venv|data)/' "$APP" >/dev/null 2>&1 || true
chown -R root:root "$APP"
chown root:adminpanel "$APP"
chmod 750 "$APP"
chmod -R go-w "$APP"
chown -R adminpanel:adminpanel "$APP/data"
chmod 700 "$APP/data"
for f in users.json panel.db panel.db-wal panel.db-shm audit.log; do
    if [ -f "$APP/data/$f" ]; then chmod 600 "$APP/data/$f"; fi
done
# 3a. the audit log can only be added to (1.3.1): the panel account can append lines but cannot
#     erase, rewrite, rename or delete them. Only root can lift this (chattr -a).
if [ ! -e "$APP/data/audit.log" ]; then
    install -m 600 -o adminpanel -g adminpanel /dev/null "$APP/data/audit.log"
fi
chattr +a "$APP/data/audit.log" 2>/dev/null || echo "adminpanel: note: this file system does not support append-only files; the audit log is still copied to the journal" >&2

# 3b. upgrade from 0.9.7 or older: the pinned SSH host key moves to the root-owned state folder,
#     where the panel account can read it but not change it. It is re-pinned from the real host key.
if [ -f "$APP/ssh_known_hosts" ]; then
    pin=/var/lib/adminpanel/ssh_known_hosts
    if [ -f /etc/ssh/ssh_host_ed25519_key.pub ]; then
        printf '127.0.0.1 %s\n' "$(cut -d' ' -f1,2 /etc/ssh/ssh_host_ed25519_key.pub)" > "$pin"
    elif [ ! -f "$pin" ]; then
        cp "$APP/ssh_known_hosts" "$pin"
    fi
    chown root:adminpanel "$pin"; chmod 640 "$pin"
    rm -f "$APP/ssh_known_hosts"
fi

# 4. sudo rules (each one is checked before it is installed)
for f in "$SHARE"/sudoers/*; do
    name=$(basename "$f")
    visudo -cf "$f" >/dev/null 2>&1 || fail "refusing to install the invalid sudo rule $name"
    install -m 0440 -o root -g root "$f" "/etc/sudoers.d/$name"
done
visudo -c >/dev/null 2>&1 || fail "the sudo configuration is invalid after installing the panel rules"

# 4b. command presets (phone app): the list lives in a root-owned file the administrator edits; an existing one is never touched
mkdir -p /etc/adminpanel
if [ ! -f /etc/adminpanel/presets.json ] && [ -f "$SHARE/presets.default.json" ]; then
    install -m 0644 -o root -g root "$SHARE/presets.default.json" /etc/adminpanel/presets.json
fi

# 4c. the APT repository's key (7.2.1): where this server uses the AdminPanel APT repository, its key gets the signing
#     subkey (packaging/debian/postinst). These systems use dnf, not apt, so there is nothing to do here.

# 4d. SELinux (7.9.1): systemd-networkd may not read files labelled var_lib_t, so the VPN keys in /var/lib/adminpanel/wg
#     get etc_t, the label its own key files in /etc/systemd/network have. The rule keeps the label through a relabel;
#     the network helper also sets it each time it uses the keys. The rule stays on removal, like the keys themselves.
if command -v selinuxenabled >/dev/null 2>&1 && selinuxenabled; then
    if command -v semanage >/dev/null 2>&1; then
        semanage fcontext -a -t etc_t '/var/lib/adminpanel/wg(/.*)?' >/dev/null 2>&1 \
            || semanage fcontext -m -t etc_t '/var/lib/adminpanel/wg(/.*)?' >/dev/null 2>&1 || true
    fi
    if [ -d /var/lib/adminpanel/wg ] && command -v restorecon >/dev/null 2>&1; then
        restorecon -R /var/lib/adminpanel/wg >/dev/null 2>&1 || true
    fi
fi

# 7.9.7: systemd before 254 (AlmaLinux and Rocky Linux 9, Debian 12, Ubuntu 22.04) can only apply the unit's
# hardening to a service that runs as its own user by also setting "no new privileges", and then sudo cannot become
# root, so every page that changes the system fails. There a drop-in turns those options off; newer systemd keeps them.
SDV=$(systemctl --version 2>/dev/null | sed -n '1s/^systemd \([0-9][0-9]*\).*/\1/p')
OLDSD=/etc/systemd/system/adminpanel.service.d/40-adminpanel-older-systemd.conf
if [ -n "$SDV" ] && [ "$SDV" -lt 254 ]; then
    mkdir -p /etc/systemd/system/adminpanel.service.d
    cat > "$OLDSD" <<'EOF'
# Made by the adminpanel package (7.9.7) because this systemd is older than 254: it would set "no new privileges"
# for these options, and sudo could not work. Removed by the package when systemd is 254 or newer, and on removal.
[Service]
LockPersonality=no
RestrictRealtime=no
ProtectKernelModules=no
ProtectKernelLogs=no
ProtectClock=no
ProtectHostname=no
RestrictNamespaces=no
SystemCallArchitectures=
EOF
    chmod 644 "$OLDSD"
elif [ -n "$SDV" ]; then
    rm -f "$OLDSD"
    rmdir /etc/systemd/system/adminpanel.service.d 2>/dev/null || true
fi

# 7.9.16: on an update too, the nginx snippet gets the File manager's longer time limits (a large copy, move or delete,
#         or a folder's size, may take more than nginx's usual 60 seconds), and the VPN port units are rewritten the way
#         this version writes them (under SELinux the forwarder runs as its own account, so it gets its SELinux domain).
SN=/etc/nginx/snippets/adminpanel-upload.conf
if [ -f "$SN" ] && [ -f "$SHARE/nginx/adminpanel-upload.conf" ] && ! cmp -s "$SHARE/nginx/adminpanel-upload.conf" "$SN"; then
    cp -p "$SN" "$SN.ap-old"
    install -m 644 "$SHARE/nginx/adminpanel-upload.conf" "$SN"
    if command -v nginx >/dev/null 2>&1 && nginx -t >/dev/null 2>&1; then
        rm -f "$SN.ap-old"
        if [ -d /run/systemd/system ]; then systemctl reload nginx >/dev/null 2>&1 || true; fi
    else
        mv -f "$SN.ap-old" "$SN"
    fi
fi
if [ -x /usr/local/sbin/adminpanel-vpnports ] && ls /etc/systemd/system/adminpanel-vpnport-*.service >/dev/null 2>&1; then
    /usr/local/sbin/adminpanel-vpnports upgrade >/dev/null 2>&1 || true
fi

# 5. services
if [ -d /run/systemd/system ]; then
    systemctl daemon-reload || true
    systemctl enable adminpanel-net-recover.service >/dev/null 2>&1 || true
    systemctl enable adminpanel.service >/dev/null 2>&1 || true
    systemctl enable --now adminpanel-backup.timer >/dev/null 2>&1 || true
    if [ "$1" -ge 2 ] && [ -z "$MIGRATED" ]; then
        # 7.9.56: restart only after this install has finished. Restarting here, under an install run from the panel's
        # Terminal page, killed that Terminal's ssh, and the hang-up stopped the install halfway.
        if systemd-run --quiet --collect --unit="adminpanel-restart-$$" --description="AdminPanel: restart after the update" \
               /usr/bin/python3 -I /usr/share/adminpanel/restart-after-install.py >/dev/null 2>&1; then
            echo "adminpanel: the panel restarts once this install has finished. An open Terminal page closes then; open it again."
        else
            systemctl try-restart adminpanel.service || true
        fi
    else
        systemctl start adminpanel.service || true
    fi
fi

echo
if [ "$1" -ge 2 ]; then              # 7.9.1: an update (or a downgrade) needs no setup
    echo "adminpanel: updated. To check it:  sudo adminpanel-selfcheck"
else
    echo "adminpanel: installed. Next step:  sudo adminpanel-setup"
fi
exit 0
