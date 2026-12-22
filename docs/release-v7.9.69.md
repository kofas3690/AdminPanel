**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.69_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).


## Liquid glass
The web panel's glass is now clear, like the liquid glass of iOS and the phone app 0.74.1, instead of frosted:

- **The top bar and the side menu** are almost clear: only a light blur, with the colours under them made a little stronger, so what scrolls under the top bar stays visible. Their words have a soft halo, so they stay readable.
- **A bright rim** catches the light on the top left and bottom right edges of the bars, buttons and cards.
- **Cards** are a little clearer.
- Unchanged: the Session menu and the page tours stay nearly solid (7.9.68), and on a phone the side menu is solid, because it slides over the page.

Not copied: iOS also bends the picture at the glass's edges, which a web page can only do with heavy filters.

All 63 pages were checked again in the light theme with axe: every text still reads at 4.5:1 or better.

## Under the hood
- `static/app.css`: the "7.9.69: liquid glass" block: `--liquid`, `--rim`, `--halo`, a clearer `--panel` and `--glass-edge`.
- `tests/test_web_look.py`: the liquid glass checks.
