#!/bin/sh
# %postun of the adminpanel .rpm (7.2.0). $1 is 0 when the package is removed, 1 or more on upgrade (then nothing is done).
# The same as the .deb's postrm "remove" (packaging/debian/postrm). An .rpm has no "purge": the data, the certificate and
# the panel's account are kept, and the last lines say how to remove them by hand.
[ "$1" = 0 ] || exit 0
for n in adminpanel adminpanel-apt adminpanel-ufw adminpanel-users adminpanel-net adminpanel-disk adminpanel-userunits adminpanel-units adminpanel-backup adminpanel-proc adminpanel-smart adminpanel-cron adminpanel-time adminpanel-certs adminpanel-du adminpanel-share adminpanel-docker adminpanel-f2b adminpanel-ports adminpanel-autoupd adminpanel-swap adminpanel-audit adminpanel-sshkeys adminpanel-logclean adminpanel-nginx adminpanel-certbot adminpanel-weblogs adminpanel-hosts adminpanel-compose adminpanel-databases adminpanel-images adminpanel-volumes adminpanel-dnetworks adminpanel-stacks adminpanel-vpnports adminpanel-schedule adminpanel-aging adminpanel-sysctl adminpanel-sshd adminpanel-presets adminpanel-freespace adminpanel-dockerclean adminpanel-offsite adminpanel-selinux adminpanel-hangguard adminpanel-panelport adminpanel-remote-apt adminpanel-remote-clock; do
    rm -f "/etc/sudoers.d/$n"
done
rm -f /etc/nginx/conf.d/adminpanel.conf
for u in /etc/systemd/system/adminpanel-vpnport-*.socket; do
    [ -e "$u" ] || continue
    b=$(basename "$u" .socket)
    if [ -d /run/systemd/system ]; then systemctl disable --now "$b.socket" "$b.service" >/dev/null 2>&1 || true; fi
    rm -f "$u" "/etc/systemd/system/$b.service"
done
userdel adminpanel-vpnfwd >/dev/null 2>&1 || true      # 7.9.16: the forwarder's account (SELinux systems)
# 7.9.7: the drop-in for systemd before 254
rm -f /etc/systemd/system/adminpanel.service.d/40-adminpanel-older-systemd.conf
rmdir /etc/systemd/system/adminpanel.service.d 2>/dev/null || true
if [ -d /run/systemd/system ]; then
    systemctl daemon-reload || true
    if command -v nginx >/dev/null 2>&1 && nginx -t >/dev/null 2>&1; then
        systemctl reload nginx >/dev/null 2>&1 || true
    fi
fi
echo "adminpanel: removed. Kept on purpose: the panel's data and Python environment in /opt/adminpanel, its certificate" >&2
echo "  (/etc/ssl/certs/adminpanel.crt, /etc/ssl/private/adminpanel.key), the command presets in /etc/adminpanel," >&2
echo "  /var/lib/adminpanel and the adminpanel account." >&2
echo "  To remove those too: sudo chattr -a /opt/adminpanel/data/audit.log; sudo rm -rf /opt/adminpanel /var/lib/adminpanel" >&2
echo "  /etc/adminpanel /etc/ssl/certs/adminpanel.crt /etc/ssl/private/adminpanel.key; sudo userdel adminpanel" >&2
exit 0
