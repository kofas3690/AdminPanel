**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_5.1.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Added
- **Databases** (a tab in the *Services* group, after *Compose*). A read-only overview of the database servers on this machine, MariaDB/MySQL and PostgreSQL. For each one it shows whether it is installed and running, the version, how long it has been up, how many connections are open and the size of every database (and the number of tables for MariaDB/MySQL). If a server is installed but not answering the page says so and points to the Services page. Nothing can be changed from this page.

### Security note
- A new root helper, `adminpanel-databases`, takes **no input** from the caller: it accepts only `list` and `check` and runs a few fixed queries (version, uptime, connection count, database sizes). It never reads table contents, user accounts or passwords, and never changes anything. MariaDB is reached as root through its local socket and PostgreSQL as the `postgres` user, both without reading any saved credentials. The remote-management account (Servers page) does **not** get these rules.
