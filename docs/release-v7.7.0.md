**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.7.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux and Rocky Linux (preview): `sudo dnf upgrade ./adminpanel-7.7.0-1.noarch.rpm`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New on Fedora, AlmaLinux and Rocky Linux: Websites, and every page
Sixth step of Fedora support. **Websites** now works there, so no page is hidden on these systems any more.
- **Sites:** the page lists the sites nginx serves from `/etc/nginx/conf.d`, as Fedora keeps them. **Test** and **Reload** work as on Debian: reloading first runs nginx's own test and leaves nginx alone if it fails.
- **SELinux:** with SELinux enforcing, nginx may read only folders labelled for the web server. A site whose folder is labelled otherwise (a home folder, say) gets a red note with the two commands that label it:
  `sudo semanage fcontext -a -t httpd_sys_content_t '/path(/.*)?' && sudo restorecon -R '/path'`
  The panel never relabels anything by itself.
- **HTTPS certificates:** the certificate page knows Fedora's renewal timer, `certbot-renew.timer`.
- **Logs:** the web server's logs in `/var/log/nginx` work as before.

Last step: a dnf repository for AdminPanel (7.8.0), so Fedora servers update with `dnf upgrade` too.

On Debian and Ubuntu nothing changes.

### Under the hood
- `adminpanel-nginx` reads each site folder's SELinux label (`security.selinux`). It changes nothing.
- `adminpanel-certbot` checks both timer names.
- The self-check asks every helper on Fedora.
- New test: `tests/test_fedora_websites.py`.
