**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.14.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Gradient style on the History charts and Storage meters
- **History charts** (Overview) use the same cyan, green and yellow as the dials, with a soft fade under each line.
- **Storage usage meters** are rounded gradient bars. They turn warm from 75 % full and pink-orange from 95 %.
- The live sparklines on the Overview cards use the same colours. Both themes are supported.
- No new package, no setting changes, no API changes.
