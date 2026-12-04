"""tools/screenshots.py (7.1.1): the README's screenshot table is exactly the tool's list, the names are unique and plain,
every page it opens is a page of the panel, addresses are refused unless they are just https://HOST:PORT, and the release
check stops a release whose README shows a picture that is not there. (The tool itself was run against a running panel.)"""
import importlib.util, os, re, subprocess, sys
fails = []
def check(c, m):
    if not c:
        fails.append(m); print("FAIL", m)
spec = importlib.util.spec_from_file_location("ss", "tools/screenshots.py"); ss = importlib.util.module_from_spec(spec); spec.loader.exec_module(ss)
names = [s[0] for s in ss.SHOTS]
check(len(names) == len(set(names)) and all(re.fullmatch(r"[a-z0-9-]+", n) for n in names), "unique plain names")
for n, path, how, cap in ss.SHOTS:
    page = path.split("?")[0].lstrip("/")
    check(os.path.exists("static/" + page), f"{n}: {page} is a page of the panel")
    check(how == "" or re.fullmatch(r"(click|scroll|element):.+", how), f"{n}: {how}")
    check(cap and "|" not in cap and "]" not in cap, f"{n}: caption")
r = open("README.md").read()
block = r.split("<!-- screenshots:")[1].split("<!-- /screenshots -->")[0]
check(ss.readme_table() in block, "the README's table is the tool's list")
check(sorted(set(re.findall(r"screenshots/([a-z0-9-]+)\.png", block))) == sorted(names), "the same names")
for bad in ("https://x:1/login.html", "https://x:1/?a=b", "file:///etc/passwd", "https://x y:1"):
    p = subprocess.run([sys.executable, "tools/screenshots.py", bad, "--user", "k"], capture_output=True, text=True, stdin=subprocess.DEVNULL)
    check(p.returncode == 2 and "address" in p.stderr, f"refused {bad}")
p = subprocess.run([sys.executable, "tools/screenshots.py", "https://x:1", "--user", "k", "--only", "nope"], capture_output=True, text=True, stdin=subprocess.DEVNULL)
check(p.returncode == 2 and "not a screenshot name" in p.stderr, "unknown --only")
p = subprocess.run([sys.executable, "tools/screenshots.py", "--list"], capture_output=True, text=True)
check(p.returncode == 0 and "offsite" in p.stdout and "| | |" in p.stdout, "--list")
check("README shows screenshots that are not there" in open("tools/release-check.sh").read(), "the release check looks for them")
print("OK" if not fails else f"{len(fails)} failed")
sys.exit(1 if fails else 0)
