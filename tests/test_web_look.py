"""7.9.67: the web panel follows the phone app's new look (app 0.73.0): purple, teal and ember, charcoal or off-white,
see-through glass panels over three soft lights. These checks keep the pieces in place."""
import re
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)

css = open("static/app.css").read()
i = css.index("7.9.67: the new look")
look = css[i:]
check(i > css.index("7.9.62: phones"), "the new look comes after the older rules, so it wins")

def block(sel):
    m = re.search(re.escape(sel) + r" \{([^}]*)\}", look)
    return m.group(1) if m else ""
dark, light = block(":root"), block(':root[data-theme="light"]')
for name in ("--bg", "--panel", "--panel2", "--accent", "--ok", "--warn", "--crit", "--d1", "--d2", "--light1", "--btn-bg", "--bar-bg"):
    check(name + ":" in dark and name + ":" in light, f"{name} is set for both themes")
check("--accent: #b794ff" in dark and "--accent: #6d3df2" in light, "purple is the main colour in both themes")
check("--bg: #0e0e10" in dark and "--bg: #f5f4f8" in light, "charcoal and off-white pages")
check(re.search(r"--panel: rgba\([^)]*\.0?\d+\)", dark) and re.search(r"--panel: rgba\([^)]*\)", light), "panels are see-through (glass)")
check(not re.search(r"--panel2: rgba", dark + light), "but menus, tips and sticky headers stay solid, so text under them never shows through")
lights = block("body::before")
check("pointer-events: none" in lights and "z-index: -1" in lights and lights.count("radial-gradient") == 3,
      "three soft lights behind every page, which never catch a click")
check("backdrop-filter" in look and re.search(r"\.topbar, aside\.side, \.menu-pop, \.tour-card, \.login-card", look),
      "only the bars, menus and pop-ups blur what is behind them")
check(not re.search(r"\.card[^{]*\{[^}]*backdrop-filter", look), "cards do not blur (keeps scrolling smooth)")
phone = look[look.index("@media (max-width: 900px)"):]
check("aside.side { background: var(--panel-solid); }" in phone, "the phone menu that slides over the page is solid")
check("background: var(--primary)" in look and "--primary: linear-gradient(90deg, #6d3df2, #a57bff)" in dark, "main buttons are purple with a glow")
check("body .dbar .seg button.on" in look, "the Dashboard's chosen range is purple too (beats the page's own rule)")

if fails:
    raise SystemExit(f"{len(fails)} failed")
print("ALL OK")
