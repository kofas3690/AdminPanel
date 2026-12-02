**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.74.0_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### New: stacks, write a docker-compose.yml in the panel and deploy it
The **Compose** tab has a new **Stacks** section for administrators, like Portainer's stacks.

- **New stack** opens an editor:
  - a name, which becomes the Compose project name;
  - the compose file, in a monospace editor where Tab puts in two spaces;
  - examples to start from: an empty file, a web server (nginx), a media server (Jellyfin), and PostgreSQL with Adminer.
- **Check** lists every problem in the file without saving it.
- **Save** checks the file and keeps it.
- **Save and deploy** also runs `docker compose up -d`. Its progress shows as it goes, including the downloads of the images.
- **Each stack is a card** showing whether it is running or not deployed, its services with their images and ports, and who saved it and when.
  - **Edit** opens the saved file.
  - **Deploy** starts it again with the saved file, for example after you changed it.
  - **Take down** removes its containers and networks. Its volumes and folders stay, so deploying it again brings it back with its data.
  - **Delete** removes the stack's file and folder after you type its name. It works only once the stack is down. Volumes stay.
- **Deployed stacks also appear** under *All Compose projects*, with Start, Stop, Restart, Pull images and Log as before.

**What a stack may not do.** Docker runs everything as root, so the file is checked twice, when it is saved and again before every deploy:
- **As written:** builds, `env_file`, `extends`, `include`, `configs` and `secrets` are refused, because Docker would read files of this machine for them. So are privileged mode, devices, the host's network, processes or memory, `sysctls`, and any setting the editor does not know. Volumes and networks must use the local and bridge drivers, without `driver_opts`.
- **As Docker reads it,** after `${VARIABLES}` and `./` paths are filled in (`docker compose config`):
  - no folder of the system itself may be mounted, such as `/`, `/etc`, `/root`, `/usr`, `/var/lib/docker`, Docker's socket, or a folder holding one of them like `/var` or `/home`. Links are followed.
  - no dangerous capabilities, such as `SYS_ADMIN` or `ALL`;
  - only the `no-new-privileges` security option.
- **Ordinary folders are fine,** such as `/srv/media` or `/mnt/disk1/films`.
- **`./config` is a folder of the stack itself,** in `/srv/adminpanel-stacks/NAME/`. A stack cannot reach another stack's folder.
- **A name already used** by a Compose project made on the command line is refused, so the panel never takes it over.

**Who can use it.** Stacks are for administrators only, because a stack file can hold passwords and deploying one is as strong as root. Operators still see and run the deployed projects under *All Compose projects*, and read their files with passwords hidden, as before. Nothing about stacks is open to the phone app. Every save, deploy, take-down and delete goes in the audit log.

### Under the hood
- **New root helper `adminpanel-stacks`,** with the commands `list`, `read NAME`, `check NAME`, `save NAME BY`, `up NAME`, `down NAME` and `delete NAME`, plus its sudo rule.
  - Files are kept in `/srv/adminpanel-stacks/NAME/compose.yaml`: the folder is 0700 and the file 0600, both owned by root.
  - Files can be at most 256 KB.
  - `down` never removes volumes.
- **New routes**, all in `roles.ADMIN_ONLY`:
  - `GET /api/compose/stacks` and `/api/compose/stacks/file`;
  - `POST /api/compose/stacks/check`, `/save`, `/deploy`, `/down` and `/delete`.
- **A deploy runs as a job,** like a download on the Containers page. It is followed at `/api/containers/jobs/ID`, and the progress by parts now also reads Compose's way of printing a download.
- **The self-check, postrm and build** know the new helper.
- **New package needed: `python3-yaml`** (in Depends), so the helper can read compose files. `docker.io` and `docker-compose-v2` stay suggested, as before.
- **New `tests/test_stacks.py`** covers:
  - 18 refusals of the file as written;
  - the system folders, including a link to `/etc`;
  - 11 refusals of Docker's reading of the file;
  - when Docker Compose is installed, the real `docker compose config`, including `${X:-/etc}` and `../other`;
  - save, read, list and delete, including the 0600/0700 modes, a project made elsewhere, a stack that still has containers, and bad names;
  - the routes: operators refused, the 256 KB limit, deploy as a job with progress, the audit log;
  - the sudo rule, the packaging and the page.
