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
check('querySelectorAll("#tbar button:not(.always)")) b.disabled = !connected' in js, "they switch on only while connected")
check("const sendRaw = (d) => { if (ws && ws.readyState === WebSocket.OPEN)" in js, "nothing is sent unconnected")
check("navigator.clipboard.readText()" in js and "term.paste(t)" in js, "Paste reads the clipboard and pastes the way the terminal does")
check("Long-press the box above, choose Paste, then Send." in js, "a refused clipboard explains the other way")
check("applicationCursorKeysMode" in js, "arrows follow the terminal's cursor mode (less, vim, top)")
check(".termkeys { display: flex; flex-wrap: wrap;" in css, "the keys wrap on a narrow screen")
check(all(" src=" in t for t in re.findall(r"<script[^>]*>", html)), "no inline script (the security policy forbids it)")
check("onclick=" not in html, "no inline handlers")
# 6.52.1: text size, pinch, recent commands
for i in ("fsdown", "fsup", "fsval", "trecent", "trlist", "trclear"):
    check(f'id="{i}"' in html, f"#{i} on the page")
check("FS_MIN = 8, FS_MAX = 28" in js and "Math.max(FS_MIN, Math.min(FS_MAX" in js, "the text size stays between 8 and 28")
check('localStorage.setItem("adminpanel.termFont"' in js and "try {" in js, "the size is remembered in this browser, and a refused storage does not break the page")
check('{ passive: false }' in js and "e.preventDefault();" in js and "e.touches.length !== 2" in js, "two fingers zoom the terminal's text, not the page")
rec = js[js.index("---- recent commands"):]
check("sessionStorage" in rec and "localStorage" not in rec, "recent commands live only in this tab (sessionStorage), never kept for good")
check("/^\\s/.test(line)" in rec and "RECENT_MAX = 20" in rec, "a line starting with a space is not kept; at most 20")
check("tline.value = line" in rec and "sendRaw" not in rec, "tapping a recent command only fills the box; nothing runs until Send")
check("b.textContent = line" in rec and "innerHTML" not in js, "commands are shown as text")
check('class="always"' in html and "#tbar button:not(.always)" in js, "text size and recent commands work while disconnected")
# 7.9.2: right-click and Ctrl+Shift+C / V copy and paste, as in a desktop terminal
cp = js[js.index("Copy and paste with the mouse"):js.index("term.onData(")]
check('addEventListener("contextmenu"' in cp and "if (e.shiftKey) return;" in cp and "e.preventDefault();" in cp,
      "right-click is the terminal's; Shift+right-click keeps the browser's menu")
check("const sel = term.getSelection();" in cp and "copyText(sel)" in cp and "pasteFromClipboard()" in cp,
      "with a selection it copies, without one it pastes")
check("term.attachCustomKeyEventHandler(" in cp and 'k === "c"' in cp and 'if (k === "v") return false;' in cp,
      "Ctrl+Shift+C copies, Ctrl+Shift+V is left to the browser's own paste")
check("!e.ctrlKey || !e.shiftKey" in cp, "plain Ctrl+C and Ctrl+V still reach the program")
check(cp.count("term.paste(t)") == 1 and "Connect first." in cp, "pasting goes through term.paste, and nothing is sent unconnected")
check("Right-click pastes" in html, "the page says so")

print("\n".join(fails) if fails else "terminal paste ok")
sys.exit(1 if fails else 0)
