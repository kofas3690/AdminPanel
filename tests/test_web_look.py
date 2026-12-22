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
check("background: var(--primary)" in look and "--primary: linear-gradient(90deg, #5b2be0, #8257f5)" in dark, "main buttons are purple with a glow")
# 7.9.68: the light theme, checked with axe on all 63 pages: every text colour reads at 4.5:1 or better
def lum(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    c = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]
def ratio(a, b):
    la, lb = lum(a), lum(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)
for v in ("--ok", "--warn", "--crit", "--accent", "--muted"):
    col = re.search(re.escape(v) + r": (#[0-9a-f]{6})", light).group(1)
    check(ratio(col, "#f1eff6") >= 4.5, f"light theme {v} {col} reads on the palest panel ({ratio(col, '#f1eff6'):.2f}:1)")
for end in ("#5b2be0", "#8257f5"):
    check(ratio("#ffffff", end) >= 4.5, f"white text on the main button's gradient end {end} ({ratio('#ffffff', end):.2f}:1)")
check(".menu-pop, .tour-card, .login-card { background: var(--pop-bg); }" in look and "--pop-bg: rgba(255, 255, 255, .94)" in light,
      "pop-ups are nearly solid, so the page under the Session menu does not show through its words")
check("body .pill.different { color: #fff; }" in look, "the Kernel page's Different pill: white on amber")
check("body .dbar .seg button.on" in look, "the Dashboard's chosen range is purple too (beats the page's own rule)")

# 7.9.69: liquid glass, as the phone app 0.74.1
j = css.index("7.9.69: liquid glass")
liq = css[j:]
check(j > i, "the liquid glass comes after the new look, so it wins")
check("blur(6px) saturate(180%)" in liq and "--liquid: rgba(255, 255, 255, .055)" in liq and "--liquid: rgba(255, 255, 255, .40)" in liq,
      "the bars are clear: a light blur with stronger colour, a thin fill")
check(liq.count("--rim:") == 2 and "inset 1px 1px 0" in liq and "inset -1px -1px 0" in liq, "a bright rim at the top left and bottom right, in both themes")
check("text-shadow: var(--halo)" in liq, "words on the bars have a halo")
check("aside.side { background: var(--panel-solid); }" in liq.split("@media (max-width: 900px)")[1], "the phone menu stays solid")
check(".menu-pop" not in liq and ".tour-card" not in liq, "pop-ups keep their nearly solid background")

if fails:
    raise SystemExit(f"{len(fails)} failed")
print("ALL OK")
