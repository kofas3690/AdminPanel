**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.71.1_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fixed: downloads and starts on the Containers page looked stuck
These were found while starting Jellyfin, whose image is 2.5 GB.

- **Real progress.** Docker prints no amounts when it is not writing to a terminal. The page now counts the image's parts instead, for example *Downloading: 4 of 9 parts done, 2 min 10 s*, then *Unpacking*. It does this for **Download an image** and for **New container**.
- **A start shows its download.** When the image was not on the server yet, **New container** used to say only "Working…" until Docker had silently downloaded it. Now the image is downloaded first, with the same progress, and then the container starts.
- **Leaving the page no longer loses the job.** A download or start keeps going on the server. Coming back to Containers shows the one still running, or how the last one ended in the past 30 minutes. When a start finished meanwhile, its details open.
- **Downloads may take an hour** (they were stopped after 15 minutes), so a large image on a slow line can finish.
- **An error is shown once,** not twice.
- **A warning for read-only settings folders.** Ticking *read only* on `/config`, `/data`, `/cache`, `/db` and similar places now warns that the container usually needs to write there, both next to the box and in the confirmation. A Jellyfin with `/config` read only cannot save its settings.

### Under the hood
- **`adminpanel-docker run`** first checks whether the image is here (`docker image inspect`). If it is not, it downloads it, printing each line, and then starts the container. Its last line is `RESULT {"id": ...}`.
- **New route `GET /api/containers/jobs`:** the running job and the ones that ended in the last 30 minutes. Each job now carries `progress` (parts, downloaded, unpacked, seconds).
- **Tests:** `tests/test_containers_run.py` now also checks:
  - the progress counted from Docker's lines;
  - that a running download is listed by `/jobs` while it runs;
  - that a start shows its download, and `RESULT` is not shown;
  - that the helper downloads a missing image before `docker run`.
- **No new packages.**
