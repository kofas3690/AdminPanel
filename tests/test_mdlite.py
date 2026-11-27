"""Release notes, formatted (6.60.1): static/page/mdlite.js reads the Markdown of a release's notes into plain data and
builds the page from it with createElement and textContent only. Run with node on a tiny stand-in document; skipped
where node is not installed (the static checks still run)."""
import json, os, shutil, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
JS = ROOT / "static/page/mdlite.js"
fails = []
def check(c, m):
    if not c:
        fails.append(m); print("FAIL", m)

src = JS.read_text()
for bad in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval(", "new Function", "setAttribute(\"on", "javascript:"):
    check(bad not in src, f"mdlite.js never uses {bad}")
check("https:\\/\\/" in src, "links only when they start with https://")
check('<script src="/page/mdlite.js"></script>\n<script src="/page/selfupdate.js"></script>' in (ROOT / "static/updates.html").read_text(), "Software updates loads it before selfupdate.js")
check("window.mdlite.render(window.mdlite.parse(text))" in (ROOT / "static/page/selfupdate.js").read_text(), "the release notes use it")

node = shutil.which("node")
if not node:
    print("note: node is not installed here, so mdlite.js itself was not run")
else:
    runner = r"""
const md = require(process.argv[1]);
// a tiny document: enough for render(), and a way to print what was built
function el(tag) { return { tag, kids: [], attrs: {}, set textContent(v) { this.kids = [{ text: String(v) }]; },
  appendChild(k) { if (k.frag) this.kids.push(...k.kids); else this.kids.push(k); return k; },
  set href(v) { this.attrs.href = v; }, set target(v) { this.attrs.target = v; }, set rel(v) { this.attrs.rel = v; }, set className(v) { this.attrs.class = v; } }; }
const doc = { createElement: el, createTextNode: (t) => ({ text: t }), createDocumentFragment: () => Object.assign(el("#frag"), { frag: true }) };
function show(n) { if ("text" in n) return n.text.replace(/&/g, "&amp;").replace(/</g, "&lt;");
  const a = Object.entries(n.attrs).map(([k, v]) => ` ${k}="${v}"`).join(""); return `<${n.tag}${a}>${n.kids.map(show).join("")}</${n.tag}>`; }
const cases = JSON.parse(require("fs").readFileSync(0, "utf8"));
const out = cases.map((t) => { const f = md.render(md.parse(t), doc); return f.kids.map(show).join(""); });
console.log(JSON.stringify({ out, blocks: md.parse(cases[0]).length }));
"""
    cases = [
        "**Install**\n\n```bash\nsudo apt update\nsudo apt install ./adminpanel_6.60.1_all.deb\n```\n\n### New: release notes\nWith app **0.44.0**, the *Updates* screen shows them.\n- one `code` here\n- two\n  continued\n\n| It is | What to do |\n|---|---|\n| **Waiting** | Answer it in `pts/2` |\n| Paused | Type `fg` |\n\n1. first\n2. second\n\n> a quote\n\n---\nEnd [the guide](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).",
        "<script>alert(1)</script> <img src=x onerror=alert(2)> [bad](javascript:alert(3)) [http](http://example.com) snake_case_name a * b 2*3*4",
        "# Heading 1\n###### Six\nplain\\*not italic\\*",
        "",
        "- **What to do:**\n\n  | It is | Do |\n  |---|---|\n  | Paused | `fg` |\n\n- **When:** later",
    ]
    r = subprocess.run([node, "-e", runner, str(JS)], input=json.dumps(cases), capture_output=True, text=True, timeout=30)
    check(r.returncode == 0, f"node ran it: {r.stderr[-400:]}")
    if r.returncode == 0:
        res = json.loads(r.stdout); a, b, c, d, e = res["out"]
        check(a.startswith("<p><strong>Install</strong></p><pre><code>sudo apt update\nsudo apt install ./adminpanel_6.60.1_all.deb</code></pre>"), f"bold and a code block: {a[:160]}")
        check("<h6>New: release notes</h6>" in a, f"### becomes a small heading: {a}")
        check("<p>With app <strong>0.44.0</strong>, the <em>Updates</em> screen shows them.</p>" in a, "bold and italic in a line")
        check("<ul><li>one <code>code</code> here</li><li>two continued</li></ul>" in a, f"a list, with a continued item: {a}")
        check('<div class="mdtable"><table><thead><tr><th>It is</th><th>What to do</th></tr></thead><tbody><tr><td><strong>Waiting</strong></td><td>Answer it in <code>pts/2</code></td></tr><tr><td>Paused</td><td>Type <code>fg</code></td></tr></tbody></table></div>' in a, f"a table: {a}")
        check("<ol><li>first</li><li>second</li></ol>" in a and "<blockquote><p>a quote</p></blockquote>" in a and "<hr></hr>" in a, "numbered list, quote, line")
        check('<a href="https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md" target="_blank" rel="noopener noreferrer">the guide</a>' in a, "an https link opens in a new tab, without access back")
        check(b == "<p>&lt;script>alert(1)&lt;/script> &lt;img src=x onerror=alert(2)> [bad](javascript:alert(3)) [http](http://example.com) snake_case_name a * b 2*3*4</p>"
              or "<p>&lt;script>alert(1)&lt;/script> &lt;img src=x onerror=alert(2)> [bad](javascript:alert(3)) [http](http://example.com) snake_case_name a * b 2<em>3</em>4</p>" == b,
              f"HTML stays text; javascript: and http: links stay text; snake_case and a lone * stay as they are: {b}")
        check("<a" not in b and "<script" not in b and "<img" not in b, "nothing from the text becomes an element")
        check(c == "<h4>Heading 1</h4><h6>Six</h6><p>plain*not italic*</p>", f"heading levels; an escaped * stays a *: {c}")
        check(d == "", "empty notes: nothing")
        check(e == '<ul><li><strong>What to do:</strong></li></ul><div class="mdtable"><table><thead><tr><th>It is</th><th>Do</th></tr></thead><tbody><tr><td>Paused</td><td><code>fg</code></td></tr></tbody></table></div><ul><li><strong>When:</strong> later</li></ul>', f"a table under a list item: {e}")
print("\n".join(fails) if fails else "mdlite ok")
sys.exit(1 if fails else 0)
