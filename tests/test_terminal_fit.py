"""7.9.15: the Terminal page's xterm.js fills its box and stays fitted. With border-box sizing, the fit addon counted the
box's padding, so the last row and columns were cut off; it was fitted again only when the window was resized; and
xterm's default font list (courier first) left box-drawing characters to another font, which spaced them out on Kali.
Measured in Chromium: before, the text ran 6 to 14 px past the bottom of its box; after, it stays inside at every size."""
import re
from pathlib import Path
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)
html = Path("static/terminal.html").read_text()
js = Path("static/page/terminal.js").read_text()
css = Path("static/app.css").read_text()
check('<div id="term"><div id="termin"></div></div>' in html, "the terminal has an inner box")
check('term.open(document.getElementById("termin"))' in js and 'term.open(document.getElementById("term"))' not in js, "xterm.js opens in the inner box")
check(re.search(r"#termin \{ width: 100%; height: 100%; \}", css) is not None and "#termin" in css and "padding" not in css.split("#termin {")[1].split("}")[0],
      "the inner box has no padding of its own")
check("new ResizeObserver(refit).observe(document.getElementById(\"termin\"))" in js, "fitted again whenever its box changes size")
check("document.fonts.ready.then(" in js, "and once the fonts have loaded")
check('window.addEventListener("resize", layout)' in js and "function layout()" in js and "window.innerHeight - box.getBoundingClientRect().top" in js,
      "the box fills the window down to the command line")
check("requestAnimationFrame" in js.split("function refit()")[1].split("}")[0] + js.split("function refit()")[1].split("function layout")[0], "fits are batched into one per frame")
check('"DejaVu Sans Mono"' in js and "fontFamily: TERM_FONT" in js and js.index('"DejaVu Sans Mono"') < js.index("monospace'"), "a monospace font with box-drawing glyphs comes first")
check("rescaleOverlappingGlyphs: true" in js, "wide characters are scaled into their cell")
check("fit.fit();                       // new columns and rows" in js, "A+ and A- still fit again")
print("\n" + ("ALL OK" if not fails else f"{len(fails)} FAILED"))
raise SystemExit(1 if fails else 0)
