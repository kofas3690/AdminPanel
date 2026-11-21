**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.22.0_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### Fix: the logo showed as a black square in the phone app
- Some distribution logos (the Ubuntu one is an example) colour their shapes with a CSS `<style>` block. Browsers handle that, but the phone app's SVG drawer ignores it, so every shape came out black.
- The phone call `GET /api/mobile/v1/distro` now copies simple class rules onto each shape before sending the logo. A logo that uses CSS it cannot translate is not sent at all, so the app shows no logo instead of a black square. The web pages are unchanged.
- Works with phone app 0.23.1, which also refuses to draw an SVG that still contains a `<style>` block.
