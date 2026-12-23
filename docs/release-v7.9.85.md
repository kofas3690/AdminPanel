**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.85_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## The firewall is read far less often (polkitd memory)

On Fedora, RHEL, AlmaLinux and Rocky, the panel reads the firewall through firewalld. Each reading is many `firewall-cmd` runs, and firewalld asks polkit for permission on each one. polkitd's memory grows a little with every question. On one RHEL 10 server it reached 6 GB (82% of the memory) after 11 days, with about 3 questions a second. The Quick VPN page (every 10 seconds while open), the VPN alerts (every minute) and the Blocked addresses page each read it.

- A firewall reading is now reused for up to 2 minutes and shared by everyone asking at the same moment. A reading that failed is never kept.
- Anything that changes the firewall forgets the readings at once, so the next look is fresh. That covers a rule added or removed, an address blocked or unblocked, VPN-only, network settings applied, VPN ports, and moving the panel's port.
- The **Firewall** page still reads afresh each time it opens. Live connections (stale connections) are always read afresh.
- The firewall helper reads the rules once per run instead of up to four times.

**If polkitd has grown already:** `sudo systemctl restart polkit` frees the memory at once. It is safe and touches neither the panel nor SSH.

## The release check cleans up after its tests

Tests leave temporary files behind. Over many release checks they filled /tmp until every test failed with "Disk quota exceeded" (on newer systems /tmp is a memory disk with a limit for each user).

- Each test now gets a temporary folder of its own, removed as soon as it ends.
- Before the tests, the release check makes sure there is room: it writes a 300 MB file. If it cannot, it gives one clear FAIL instead of a hundred failed tests, with the command that clears what earlier runs left: `find /tmp -maxdepth 1 -user $USER -name 'tmp*' -mmin +60 -exec rm -rf {} +`
- More than 20 such leftover folders give a WARN with the same command.

## Under the hood
- `firewall.run` reuses the readings `status`, `added`, `blocks` and `vpnonly-status` for `READ_FOR` (120 s). `firewall.forget()` is called after any other firewall command, and by `network.run` (apply, confirm, revert), `vpnports.run` (add, remove) and `panelport.helper`. Blocked addresses reads through `firewall.run`.
- `adminpanel-ufw`: `fw_rules()` is kept for the run and dropped by `fw_change()`.
- New test `tests/test_firewall_reads.py`; `tests/test_firewalld.py` counts the firewall-cmd runs of one reading.
- `tools/release-check.sh`: `run_one` gives each test its own `TMPDIR`; `tmp_room` checks for room first. `tests/test_release_parallel.py` covers both.
