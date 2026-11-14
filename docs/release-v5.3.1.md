**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_5.3.1_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Security
- **Compose page hardened further.** The compose files of a project come from labels on its containers, and anyone who can create containers can set those labels. The helper already required the file and every folder above it to be owned by root or a docker-group member and not writable by others. It now also ignores a recorded file unless, after links are resolved, it is a regular `.yml` or `.yaml` file of at most 1 MB, and it opens the file without following links. Before this, a forged label naming a root-owned file such as `/etc/shadow` could make the *Compose file* view read it as root. The helper's other limits are unchanged: only projects Docker lists, a fixed set of verbs, no `down`, no volumes, no `exec`.
- **The page now shows who owns a compose file**, and the *Apply* confirmation warns when the owner is not root, because applying runs that file with root's rights and its owner can change what it does.
