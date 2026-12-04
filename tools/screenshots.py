#!/usr/bin/env python3
"""Retake the README's screenshots from a running panel (7.1.1).

Signs in once (it asks for the password and the 6-digit code; nothing is stored), opens each page in a headless Chromium
at 1280x900 in the dark theme, and saves screenshots/NAME.png. Run it from your own computer against your own test server,
then look at the pictures and commit them. Every picture shows what that server shows (its name, its addresses, its users),
so use a test server; --hide-ips writes documentation addresses (192.0.2.x, 2001:db8::) in place of the real ones first.

    pip install playwright && python3 -m playwright install chromium
    python3 tools/screenshots.py https://192.168.1.20:8443 --user kofi [--hide-ips] [--only backups,offsite] [--list]

The panel's own certificate is usually self-signed, so certificate errors are ignored for this address only. It signs out
at the end. The README's table (between the screenshots markers) lists these same names, in this order."""
import argparse, getpass, json, os, re, sys

# name, page, what to do first (none | click:SELECTOR | scroll:SELECTOR | element:SELECTOR), caption for the README
SHOTS = [
    ("dashboard", "/index.html", "", "Overview"),
    ("history", "/index.html", "scroll:#hist", "History graphs on the Overview"),
    ("systemd-units", "/units.html", "", "Services"),
    ("containers", "/containers.html", "", "Containers"),
    ("container", "/container.html?id={container}", "", "A container's own page"),
    ("stacks", "/compose.html", "", "Stacks (Compose)"),
    ("images", "/images.html", "", "Images"),
    ("docker-disk", "/dockerclean.html", "", "Docker disk and container logs"),
    ("storage-overview", "/storage.html", "", "Storage"),
    ("health", "/storage.html", "click:button[data-t=\"health\"]", "Disk health"),
    ("network-management", "/network.html", "", "Networking, activity"),
    ("network-configuration", "/network.html", "click:[data-tab=\"config\"]", "Networking, configuration"),
    ("vpn", "/vpn.html", "", "Quick VPN"),
    ("proxy", "/proxy.html", "", "Proxy"),
    ("firewall", "/firewall.html", "", "Firewall"),
    ("servers", "/fleet.html", "", "Servers"),
    ("remote-services", "/remote.html", "", "Another server's services"),
    ("system-updates", "/updates.html", "", "Software updates"),
    ("backups", "/backups.html", "", "Backups"),
    ("offsite", "/backups.html", "element:#offsite", "Copy to another server, and getting a backup back"),
    ("hardware", "/hardware.html", "", "Hardware"),
    ("processes", "/processes.html", "", "Processes"),
    ("logs", "/logs.html", "", "Logs"),
    ("alerts", "/alerts.html", "", "Alerts"),
    ("users", "/users.html", "", "Accounts"),
    ("security-check", "/seccheck.html", "", "Security check"),
    ("ssh-keys", "/sshkeys.html", "", "SSH keys"),
    ("logins", "/logins.html", "", "Login history"),
    ("logins-failed", "/logins.html", "click:[data-tab=\"bad\"]", "Failed login attempts"),
    ("groups", "/groups.html", "", "Groups"),
    ("file-manager", "/files.html", "", "File manager"),
    ("terminal", "/terminal.html", "", "Terminal"),
]

# Text that looks like an address is swapped, the same real address always for the same stand-in, before each picture.
HIDE_JS = r"""() => {
  const map = window.__apMap || (window.__apMap = new Map());
  const v4 = /\b(?!(?:127|0)\.)(?:\d{1,3}\.){3}\d{1,3}\b/g, v6 = /\b(?:[0-9a-f]{1,4}:){2,7}[0-9a-f]{1,4}\b/gi;
  const sub = (t) => t.replace(v4, (m) => { if (!map.has(m)) map.set(m, "192.0.2." + (map.size + 10)); return map.get(m); })
                      .replace(v6, (m) => { if (!map.has(m)) map.set(m, "2001:db8::" + (map.size + 10).toString(16)); return map.get(m); });
  const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let n = w.nextNode(); n; n = w.nextNode()) { const t = sub(n.nodeValue); if (t !== n.nodeValue) n.nodeValue = t; }
  for (const i of document.querySelectorAll("input, textarea")) { const t = sub(i.value || ""); if (t !== i.value) i.value = t; }
}"""


def main():
    ap = argparse.ArgumentParser(description="Retake the README's screenshots from a running panel.")
    ap.add_argument("url", nargs="?", help="the panel's address, like https://192.168.1.20:8443")
    ap.add_argument("--user", help="the panel account to sign in with (an administrator sees every page)")
    ap.add_argument("--out", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "screenshots"))
    ap.add_argument("--only", default="", help="comma-separated names, to retake only these")
    ap.add_argument("--hide-ips", action="store_true", help="show documentation addresses in place of the real ones")
    ap.add_argument("--wait", type=int, default=2500, help="milliseconds to let each page load its data (default 2500)")
    ap.add_argument("--list", action="store_true", help="print the names and pages, and the README table, then stop")
    a = ap.parse_args()
    if a.list:
        for n, path, how, cap in SHOTS:
            print(f"{n:24} {path:34} {how}")
        print("\n" + readme_table())
        return 0
    if not a.url or not a.user:
        ap.error("give the panel's address and --user")
    if not re.fullmatch(r"https?://[A-Za-z0-9.\-\[\]:]+/?", a.url):
        ap.error("the address is the panel's https://HOST:PORT, with nothing after it")
    only = {x.strip() for x in a.only.split(",") if x.strip()}
    unknown = only - {s[0] for s in SHOTS}
    if unknown:
        ap.error("not a screenshot name: " + ", ".join(sorted(unknown)) + " (see --list)")
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        sys.exit("Playwright is missing: pip install playwright && python3 -m playwright install chromium")
    base = a.url.rstrip("/")
    password = getpass.getpass(f"Password for {a.user}: ")
    code = input("6-digit code: ").strip()
    os.makedirs(a.out, exist_ok=True)
    done, failed = [], []
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={"width": 1280, "height": 900}, ignore_https_errors=True, color_scheme="dark")
        ctx.add_init_script("try { localStorage.setItem('adminpanel-theme', 'dark'); } catch (e) {}")
        pg = ctx.new_page()
        pg.goto(base + "/login.html")
        r = ctx.request.post(base + "/api/login", data={"username": a.user, "password": password, "code": code})
        password = code = None
        if not r.ok:
            try:
                why = r.json().get("detail") or r.text()
            except ValueError:
                why = r.text()
            b.close()
            sys.exit(f"Could not sign in: {str(why)[:200]}")
        cid = ""
        try:
            lst = ctx.request.get(base + "/api/containers").json()
            running = [c for c in lst.get("containers", []) if c.get("state") == "running"] or lst.get("containers", [])
            cid = running[0]["id"] if running else ""
        except Exception:
            pass
        try:
            for name, path, how, _cap in SHOTS:
                if only and name not in only:
                    continue
                if "{container}" in path:
                    if not cid:
                        failed.append((name, "no container on this server"))
                        continue
                    path = path.format(container=cid)
                try:
                    pg.goto(base + path, wait_until="load")
                    pg.wait_for_timeout(a.wait + (2000 if name == "terminal" else 0))
                    kind, _, sel = how.partition(":")
                    if kind == "click":
                        pg.click(sel, timeout=5000)
                        pg.wait_for_timeout(a.wait)
                    if kind == "scroll":
                        pg.locator(sel).first.scroll_into_view_if_needed(timeout=5000)
                        pg.wait_for_timeout(500)
                    if a.hide_ips:
                        pg.evaluate(HIDE_JS)
                    f = os.path.join(a.out, name + ".png")
                    if kind == "element":
                        loc = pg.locator(sel).first
                        try:                   # 7.2.0: a section that appears after the page has its data is waited for
                            loc.wait_for(state="visible", timeout=a.wait + 10000)
                        except Exception:
                            raise RuntimeError(f"{sel} is not shown (an administrator sees it, once the page has its data)")
                        if a.hide_ips:
                            pg.evaluate(HIDE_JS)
                        loc.screenshot(path=f)
                    else:
                        pg.screenshot(path=f)
                    if pg.url.rstrip("/").endswith("/login.html"):
                        raise RuntimeError("the panel signed this session out")
                    done.append(name)
                    print("saved", os.path.relpath(f))
                except Exception as e:
                    failed.append((name, str(e).splitlines()[0][:160]))
                    print("FAILED", name, failed[-1][1])
        finally:
            try:
                pg.evaluate("fetch('/api/logout', {method: 'POST'})")
            except Exception:
                pass
            b.close()
    print(f"\n{len(done)} saved, {len(failed)} failed." + ("" if not failed else " Retake them with --only " + ",".join(n for n, _ in failed)))
    print("Look at each picture before you commit it: it shows what this server shows.")
    return 1 if failed else 0


def readme_table():
    rows, cells = ["| | |", "|---|---|"], [f"![{cap}](screenshots/{n}.png)" for n, _p, _h, cap in SHOTS]
    for i in range(0, len(cells), 2):
        pair = cells[i:i + 2] + [""] * (2 - len(cells[i:i + 2]))
        rows.append(f"| {pair[0]} | {pair[1]} |")
    return "\n".join(rows)


if __name__ == "__main__":
    sys.exit(main())
