#!/bin/sh
# %preun of the adminpanel .rpm (7.2.0). $1 is 0 when the package is removed, 1 or more on upgrade (then nothing is done).
if [ "$1" = 0 ] && [ -d /run/systemd/system ]; then
    systemctl stop adminpanel.service >/dev/null 2>&1 || true
    systemctl stop adminpanel-backup.timer >/dev/null 2>&1 || true
    systemctl disable adminpanel.service adminpanel-net-recover.service adminpanel-backup.timer >/dev/null 2>&1 || true
fi
exit 0
