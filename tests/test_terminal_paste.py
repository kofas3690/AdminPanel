"""Terminal (6.48.1): a phone cannot paste into the terminal, so the page has a command line with Send, a Paste button
and the keys a phone keyboard lacks. Checks the page's parts are there and wired, and that nothing is sent unconnected.
(The behaviour itself was tried in Chromium, desktop and phone sizes, with a stand-in connection.)"""
import re, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
html = (ROOT / "static/terminal.html").read_text()
js = (ROOT / "static/page/terminal.js").read_text()
css = (ROOT / "static/app.css").read_text()
fails = []
def check(c, m):
    if not c:
        fails.append(m); print("FAIL", m)
for i in ("tline", "tsend", "tpaste", "tmsg"):
    check(f'id="{i}"' in html, f"#{i} on the page")
keys = re.findall(r'data-k="([a-z]+)"', html)
check(keys == ["tab", "ctrlc", "esc", "up", "down", "left", "right", "enter"], f"the keys: {keys}")
check(all(f"{k}:" in js for k in ("tab", "ctrlc", "esc", "enter")) and all(f"{k}: \"" in js for k in ("up", "down", "right", "left")), "every key has its bytes")
check(html.count(" disabled") >= 10, "Send, Paste and the keys start switched off")
check('querySelectorAll("#tbar button")) b.disabled = !connected' in js, "they switch on only while connected")
check("const sendRaw = (d) => { if (ws && ws.readyState === WebSocket.OPEN)" in js, "nothing is sent unconnected")
check("navigator.clipboard.readText()" in js and "term.paste(t)" in js, "Paste reads the clipboard and pastes the way the terminal does")
check("Long-press the box above, choose Paste, then Send." in js, "a refused clipboard explains the other way")
check("applicationCursorKeysMode" in js, "arrows follow the terminal's cursor mode (less, vim, top)")
check(".termkeys { display: flex; flex-wrap: wrap;" in css, "the keys wrap on a narrow screen")
check(all(" src=" in t for t in re.findall(r"<script[^>]*>", html)), "no inline script (the security policy forbids it)")
check("onclick=" not in html, "no inline handlers")
print("\n".join(fails) if fails else "terminal paste ok")
sys.exit(1 if fails else 0)
