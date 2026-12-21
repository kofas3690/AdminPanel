**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_7.9.62_all.deb
sudo adminpanel-selfcheck
```

Or, with the APT repository added: `sudo apt update && sudo apt upgrade`. Fedora, AlmaLinux, Rocky Linux and Red Hat Enterprise Linux: `sudo dnf upgrade --refresh adminpanel`.

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### The web panel on a phone
Every page was loaded at phone width (390 px) in Chrome, signed in to a real panel, and measured. What was wrong, and what changed:

- **Pages scrolled sideways** (8 pages: Storage, Network, Hardware, Services, Software updates, the Overview, VPN and Alerts). A wide table now sits in a box of its own that scrolls sideways, and the page stays still. Tables a page draws later are boxed as they appear.
- **Tab rows ran off the screen** (Storage's Overview to iSCSI target, Services' tabs): they wrap onto a second line on a narrow screen.
- **iPhone Safari zoomed in on every text box**, because they were 14 px; below 16 px it zooms on each tap. On a narrow screen every text box, list and code box is now 16 px, including the Terminal's typing box and the SSH key, YAML and file editors.
- **Buttons and checkboxes were small for a finger.** On a touch screen, buttons, lists and text boxes are at least 40 px high and checkboxes 20 px, and the menu's links have more room.
- **The Alerts page's forms** (maintenance, email, chat) were wider than the screen: their labels now sit above their fields.
- **The Overview's four dials** were one to a row, four screens tall: now two to a row on a phone.
- **The menu:** the page behind the open menu is dimmed, and a tap on it closes the menu.

After the change no page is wider than the screen, none of them has a text box under 16 px, and none has a button under 32 px.

Nothing changes on a computer screen. `tests/test_phone_layout.py` keeps these rules in place.
