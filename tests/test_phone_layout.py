"""7.9.62: the web panel on a phone. All 63 pages were loaded at 390 px wide in Chrome (by hand, with Playwright): 8 scrolled
sideways (wide tables, tab rows, the Alerts page's forms), every text box was under 16 px (iPhone Safari zooms in on
each tap) and buttons were small to hit. These checks keep the fixes in place."""
import re
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)

css = open("static/app.css").read()
shell = open("static/shell.js").read()
alerts = open("static/alerts.html").read()

def media(q):
    """The rules inside every @media block with this query, joined."""
    out = ""
    for m in re.finditer(r"@media \(" + re.escape(q) + r"\) \{", css):
        depth, i = 1, m.end()
        while depth:
            depth += {"{": 1, "}": -1}.get(css[i], 0)
            i += 1
        out += css[m.end():i]
    return out

phone = media("max-width: 900px")
check(re.search(r"input:not\(\[type=checkbox\]\)[^{]*, select, textarea \{ font-size: 16px; \}", phone), "text boxes are 16 px on a narrow screen (no zoom on tap)")
check(".content textarea { font-size: 16px !important; }" in phone, "including the pages' own code boxes and the Terminal's typing box")
check(".seg { display: flex; flex-wrap: wrap;" in phone, "tab rows wrap instead of running off the screen")
check("body.nav-open .app::after" in phone, "the open menu dims the page")
touch = media("pointer: coarse")
check("button, a.btn, select { min-height: 40px; }" in touch and "width: 20px; height: 20px" in touch, "buttons and checkboxes big enough for a finger")
small = media("max-width: 480px")
check(".cards:has(> .dialcard) { grid-template-columns: repeat(2, minmax(0, 1fr));" in small, "the Overview's dials two to a row")
check(".tscroll { overflow-x: auto;" in css and ".tscroll > table { margin: 0; }" in css, "a table's own box scrolls sideways")
check("function fitTables(root)" in shell and "new MutationObserver" in shell and "fitTables(content);" in shell,
      "every table is put in one, also those a page draws later")
check('t.closest(".tscroll, .noscrollwrap")' in shell and "overflowX" in shell, "but not twice, nor one that already scrolls")
check("!side.contains(e.target)" in shell, "a tap beside the open menu closes it")
check("@media (max-width: 600px)" in alerts and ".mailgrid, .mgrid { grid-template-columns: minmax(0, 1fr) !important;" in alerts,
      "the Alerts page's forms put labels above their fields")
print("\n" + ("ALL OK" if not fails else f"{len(fails)} FAILED"))
raise SystemExit(1 if fails else 0)
