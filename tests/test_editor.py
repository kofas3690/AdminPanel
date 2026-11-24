"""The code editor in the file manager: it is wired into the page, and its colouring is exact.

The parts that run in a browser are checked by hand; what can be checked here is that the files are
in place, that every language the editor claims is really there, and above all that colouring never
changes or leaks the text it is given (a file must not be able to put markup into the page).
"""
import json, os, re, shutil, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
JS = os.path.join(ROOT, "static", "page", "editor.js")
CSS = os.path.join(ROOT, "static", "editor.css")
HTML = open(os.path.join(ROOT, "static", "files.html")).read()
FILES_JS = open(os.path.join(ROOT, "static", "page", "files.js")).read()
APP_CSS = open(os.path.join(ROOT, "static", "app.css")).read()

# ---- the files are there and the page loads them ----
assert os.path.isfile(JS), "static/page/editor.js is missing"
assert os.path.isfile(CSS), "static/editor.css is missing"
assert '/editor.css' in HTML, "files.html does not load editor.css"
assert HTML.index("/page/editor.js") < HTML.index("/page/files.js"), "editor.js must load before files.js"
assert 'id="ehost"' in HTML, "files.html has no place to put the editor"
assert "<textarea id=\"etext\"" not in HTML, "the old plain textarea is still in files.html"
assert "CodeEditor.attach" in FILES_JS, "files.js does not use the editor"
assert "etext" not in FILES_JS, "files.js still talks to the old textarea"
# this rule used to paint over the editor's colours, so it must stay away
assert not re.search(r"#editor\s+textarea", APP_CSS), "app.css styles #editor textarea again, which hides the colours"
# a closed <dialog> must keep its display:none, or it stays in the page and the next showModal() is not modal
assert "#editor[open]" in HTML, "files.html must put the editor dialog's display on #editor[open]"
bare = re.search(r"#editor\s*\{([^}]*)\}", HTML)
assert bare and "display" not in bare.group(1), "files.html sets display on a closed #editor"
assert re.search(r"dialog\s*\{[^}]*position:\s*fixed", HTML), "files.html must pin the dialogs to the window"
# opening must not move the page, and must put the dialog back on top if it ever lost that
assert "openDialog" in FILES_JS and ':modal' in FILES_JS, "files.js does not check that the dialog is still modal"
assert "preventScroll" in open(JS).read(), "editor.js focuses without preventScroll, which scrolls the page"

# ---- every class the colouring uses has a colour in the stylesheet ----
css = open(CSS).read()
for cls in re.findall(r'\["([a-z])", ', open(JS).read()):
    assert ".t-%s {" % cls in css, "editor.css has no colour for t-%s" % cls
for side in ('.ced textarea.ced-ta', '.ced-wrap .ced-gutter', ':root[data-theme="light"] .ced'):
    assert side in css, "editor.css is missing the rule %s" % side

if not shutil.which("node"):
    print("skipped: node is not installed, so the colouring itself was not run"); sys.exit(77)

# ---- run the colouring under node, with no browser at all ----
SAMPLES = {
    "a.py": ("python", "import os\n@deco\ndef f(x='1'):  # note\n    return f\"{x}\"\n"),
    "a.js": ("javascript", "// c\nconst a = `t${1}`;\nfunction go() { return null; }\n"),
    "a.css": ("css", "/* c */\n.box { color: #fff; width: calc(100% - 2em); }\n"),
    "a.java": ("java", "@Override\npublic class A { private int n = 0x1F; }\n"),
    "a.sh": ("bash", "#!/bin/sh\n# c\nfor f in \"$@\"; do echo \"${f}\"; done\n"),
    "a.html": ("html", "<!doctype html>\n<p class=\"x\">hi</p>\n<script>var a=1;</script>\n"),
    "a.json": ("json", '{"a": 1, "b": [true, null]}\n'),
    "a.yml": ("yaml", "# c\nkey: value\nlist:\n  - one: true\n"),
    "a.sql": ("sql", "-- c\nSELECT id FROM t WHERE a = 'x';\n"),
    "a.go": ("go", "package main\nfunc main() { println(42) }\n"),
    "a.rs": ("rust", "fn main() { let v: Vec<u8> = vec![1]; }\n"),
    "a.conf": ("ini", "[Unit]\nAfter=network.target\n; note\n"),
    "/etc/nginx/sites-available/site": ("nginx", "server {\n  listen 80;\n}\n"),
    "Dockerfile": ("dockerfile", "FROM debian:12\nRUN apt-get update\n"),
    "a.md": ("markdown", "# Title\n\n**bold** and `code`\n"),
    "a.diff": ("diff", "--- a\n+++ b\n@@ -1 +1 @@\n-old\n+new\n"),
    "a.unknown": ("plain", "just words\n"),
    "run.me": ("bash", "#!/usr/bin/env bash\necho hi\n"),
}
DRIVER = r"""
const fs = require("fs"), vm = require("vm");
const ctx = { console };                       // no document, no window: loading must not need a browser
vm.createContext(ctx);
vm.runInContext(fs.readFileSync(process.argv[2], "utf8"), ctx, { filename: "editor.js" });
const CE = ctx.CodeEditor;
const samples = JSON.parse(fs.readFileSync(process.argv[3], "utf8"));
const out = { names: {}, bad: [] };
const plain = (h) => h.replace(/<span class="t-[a-z]">/g, "").replace(/<\/span>/g, "")
  .replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&amp;/g, "&");
for (const [name, [want, text]] of Object.entries(samples)) {
  const id = CE.languageFor(name, text.split("\n")[0]);
  out.names[name] = id;
  const html = CE.highlight(text, id);
  if (plain(html) !== text) out.bad.push("colouring changed the text of " + name);
  if (/<(?!\/?span\b)/.test(html)) out.bad.push("raw markup left in " + name);
  if (id !== "plain" && !html.includes("<span")) out.bad.push("nothing was coloured in " + name);
}
// a file must never be able to put markup or a quote-break into the page
const nasty = '<img src=x onerror=alert(1)> </span> "&" <script>\n';
for (const id of Object.keys(CE._langs)) {
  const h = CE.highlight(nasty, id);
  if (/<(?!\/?span class="t-|\/span)/.test(h)) out.bad.push("markup survived in " + id);
  if (plain(h) !== nasty) out.bad.push("text changed in " + id);
}
// nothing hangs or throws on odd input
const odd = ['"open', "/* open", "'''", "```", "\u0000￿", "{".repeat(4000), "#".repeat(9000), ""];
const t0 = Date.now();
for (const s of odd) for (const id of Object.keys(CE._langs)) CE.highlight(s, id);
out.oddMs = Date.now() - t0;
const big = "print('x')  # line\n".repeat(12000);
const t1 = Date.now(); CE.highlight(big, "python"); out.bigMs = Date.now() - t1; out.bigLen = big.length;
out.languages = CE.languages().length;
console.log(JSON.stringify(out));
"""
d = tempfile.mkdtemp()
drv, data = os.path.join(d, "drive.js"), os.path.join(d, "samples.json")
open(drv, "w").write(DRIVER)
open(data, "w").write(json.dumps(SAMPLES))
r = subprocess.run(["node", drv, JS, data], capture_output=True, text=True, timeout=120)
assert r.returncode == 0, "node failed: " + (r.stderr or "")[-600:]
got = json.loads(r.stdout)
assert not got["bad"], got["bad"]
for name, (want, _text) in SAMPLES.items():
    assert got["names"][name] == want, "%s was read as %s, not %s" % (name, got["names"][name], want)
assert got["languages"] >= 20, "only %d languages" % got["languages"]
assert got["oddMs"] < 10000, "odd input took %d ms" % got["oddMs"]
assert got["bigMs"] < 5000, "%d characters took %d ms" % (got["bigLen"], got["bigMs"])
print("editor ok:", got["languages"], "languages,", len(SAMPLES), "files read right,",
      "%d KB coloured in %d ms" % (got["bigLen"] // 1024, got["bigMs"]))
