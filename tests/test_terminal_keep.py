"""7.9.64: Terminal sessions that keep running. With keep=ID the SSH login runs "tmux new-session -A -s adminpanel-ID",
so restarting the panel (an update) no longer ends the shell; the page is told whether the session is kept, and why the
connection ends, so it joins a lost session again by itself but not one that was ended. A stand-in ssh is used here;
the real one was tried by hand: a loop kept counting through a panel restart, and the page joined it again."""
import json, os, stat, subprocess, sys, tempfile
d = tempfile.mkdtemp(); os.environ["ADMINPANEL_DATA"] = d
sys.path.insert(0, os.getcwd())
fails = []
def check(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c:
        fails.append(m)

import terminal
# --- the command
tmuxfile = os.path.join(d, "tmux"); open(tmuxfile, "w").write("")
terminal.TMUX = tmuxfile
cmd = terminal.tmux_command("ab12cd34")
check(cmd == [tmuxfile, "new-session", "-A", "-s", "adminpanel-ab12cd34", "\\;", "set-option", "-t", "adminpanel-ab12cd34", "mouse", "on"],
      f"tmux makes the session, or joins it when it is still there, with the mouse wheel scrolling: {cmd}")
words = subprocess.run(["bash", "-c", "printf '[%s]' " + " ".join(cmd[1:])], capture_output=True, text=True).stdout
check(words == "[new-session][-A][-s][adminpanel-ab12cd34][;][set-option][-t][adminpanel-ab12cd34][mouse][on]",
      f"the account's shell hands tmux a ; of its own, not one it acts on: {words}")
check(terminal.tmux_command("") is None and terminal.tmux_command("AB12CD34") is None and terminal.tmux_command("ab1") is None
      and terminal.tmux_command("ab12cd34;rm") is None, "only 8 to 16 lowercase letters and digits")
a = terminal.ssh_args("kofi", None, cmd)
check(a[-len(cmd) - 3:] == ["kofi", "127.0.0.1", "--", *cmd], "after the host, -- and the command")
check(terminal.ssh_args("kofi")[-2:] == ["kofi", "127.0.0.1"], "without keep, as before")
terminal.TMUX = "/no/such/tmux"
check(terminal.tmux_command("ab12cd34") is None, "no tmux on the server: an ordinary login")

# --- the connection, with a stand-in ssh that ends in each way there is
fake = os.path.join(d, "ssh")
open(fake, "w").write("""#!/usr/bin/env python3
import os, sys, json, signal, time
json.dump(sys.argv[1:], open(os.environ.get("ARGS_TO", "/dev/null"), "w"))
how = open(os.path.join(os.path.dirname(sys.argv[0]), "how")).read().strip()
if how.startswith("up"):
    sys.stdout.write("\\x1b[?1049hthe kept session\\r\\n"); sys.stdout.flush()
time.sleep(0.3)
if how.endswith("signal"):
    os.kill(os.getpid(), signal.SIGTERM)
sys.exit(int(how.split(":")[1]) if ":" in how else 0)
""")
os.chmod(fake, os.stat(fake).st_mode | stat.S_IEXEC)
terminal.SSH = fake
terminal.ENV = {**terminal.ENV, "ARGS_TO": os.path.join(d, "args.json")}
kh = os.path.join(d, "known_hosts"); open(kh, "w").write("x")
from pathlib import Path
terminal.KNOWN_HOSTS = Path(kh)
terminal.OPEN_LIMIT = 1000

from fastapi.testclient import TestClient
from argon2 import PasswordHasher
import auth
auth.save_users({"boss": {"hash": PasswordHasher().hash("Boss!pass123"), "totp": "x"}})
auth.check_totp = lambda u, s, c: c.isdigit() and len(c) == 6
from app import app
c = TestClient(app, base_url="https://testserver", client=("203.0.113.7", 4444))
assert c.post("/api/login", json={"username": "boss", "password": "Boss!pass123", "code": "123456"}).status_code == 200
H = {"origin": "https://testserver"}

def run(how, keep="ab12cd34", tmux=True):
    open(os.path.join(d, "how"), "w").write(how)
    terminal.TMUX = tmuxfile if tmux else "/no/such/tmux"
    texts, out = [], b""
    with c.websocket_connect(f"/api/terminal/ws?u=kofi&keep={keep}" if keep else "/api/terminal/ws?u=kofi", headers=H) as ws:
        while True:
            try:
                m = ws.receive()
            except Exception:
                break
            if m.get("type") == "websocket.close":
                break
            if m.get("text") is not None:
                texts.append(json.loads(m["text"]))
            elif m.get("bytes") is not None:
                out += m["bytes"]
    return texts, out

t, out = run("up:0")
check(t[0] == {"type": "session", "kept": True, "name": "adminpanel-ab12cd34", "tmux": True}, f"the page is told the session is kept: {t[:1]}")
args = json.load(open(os.path.join(d, "args.json")))
check(args[-13:] == ["127.0.0.1", "--", tmuxfile, "new-session", "-A", "-s", "adminpanel-ab12cd34", "\\;", "set-option", "-t", "adminpanel-ab12cd34", "mouse", "on"],
      f"ssh runs tmux: {args[-13:]}")
check(t[-1] == {"type": "end", "why": "exit"}, f"exit in it (ssh ends with 0): {t[-1]}")
t, _ = run("up:255")
check(t[-1] == {"type": "end", "why": "lost"}, f"ssh stopped from outside after the session came up (255, as on SIGTERM): lost, so the page joins it again: {t[-1]}")
t, _ = run("up:signal")
check(t[-1] == {"type": "end", "why": "lost"}, f"ssh ended by a signal: lost: {t[-1]}")
t, _ = run("down:255")
check(t[-1] == {"type": "end", "why": "ended"}, f"255 before the session came up (a failed sign-in): ended, not joined again: {t[-1]}")
t, _ = run("up:0", keep="")
check(t[0]["kept"] is False and t[0]["name"] == "", "without keep: not kept")
args = json.load(open(os.path.join(d, "args.json")))
check(args[-2:] == ["kofi", "127.0.0.1"], "and no command after the host")
t, _ = run("up:0", tmux=False)
check(t[0] == {"type": "session", "kept": False, "name": "", "tmux": False}, "keep asked, but no tmux on the server: the page is told, and says how to install it")
try:
    with c.websocket_connect("/api/terminal/ws?u=kofi&keep=BAD;rm", headers=H) as ws:
        ws.receive()
    refused = False
except Exception:
    refused = True
check(refused, "a keep name that is not 8 to 16 lowercase letters and digits is refused")
aud = "".join(open(os.path.join(d, f), errors="replace").read() for f in os.listdir(d) if f.startswith("audit"))
check('"kept": true' in aud.replace("'", '"').replace("True", "true") or "kept=True" in aud, "the audit log says the session was kept")

js = open("static/page/terminal.js").read()
check("function rejoin(auth)" in js and 'why === "exit"' in js and 'why === "ended"' in js and "keepId(user)" in js,
      "the page joins a lost session again, and not one that ended")
check('id="keep" checked' in open("static/terminal.html").read(), "Keep it running is on by default")
check("termUrl(user, \"key\")" in open("static/terminal-key.js").read(), "a key sign-in keeps its session too")
for f, frag in (("packaging/build.sh", "earlyoom, tmux"), ("packaging/rpm/build-rpm.sh", "earlyoom, tmux,"), ("packaging/files/usr/sbin/adminpanel-selfcheck", '"tmux:Terminal sessions')):
    check(frag in open(f).read(), f"tmux comes with the package: {f}")
print("\n" + ("ALL OK" if not fails else f"{len(fails)} FAILED"))
raise SystemExit(1 if fails else 0)
