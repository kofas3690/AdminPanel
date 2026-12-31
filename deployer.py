"""7.9.126: Deploy on push, the part that runs on the server as the connected account, never as root.

The panel sends this file to the server's own python3 (`python3 -I -c`), and "set" also keeps it as
~/.local/share/adminpanel-deploy/run.py, which one line in the account's own crontab starts every minute ("tick"). So it
goes on without the panel or a sign-in, with what the account itself may do and nothing more.

For each repository set up: every few minutes, fetch the branch it follows; when there are new commits, move forward to them
(--ff-only, as Pull), run the chosen command in the repository, then restart the chosen service. That one step needs root:
a sudo rule for exactly that command, which an administrator adds (deploys.py).
- Nothing is pulled when the branch checked out is another one, in the middle of a merge, when both sides have new commits,
  or over changes not committed: it is recorded once, and tried again when something changes.
- A command that fails, or is stopped at its time limit, is recorded with its output, and not tried again until there is
  another commit (or someone presses Run again). The files stay at the new commit.
- One that was cut off (a restart of the server) runs again at the next check.
The last KEEP runs are kept, with up to LOG_MOST of output each.
7.9.127: each result also goes to the journal, ending in [ID STEP COMMIT] (STEP is "ok" for one that worked); the panel reads
them there for its alerts. So does a remote that can't be reached for AWAY seconds, and when it answers again."""
import base64, fcntl, hashlib, json, os, re, shlex, signal, subprocess, sys, time

KEEP = 20
LOG_MOST = 200000
AWAY = 3600
MARK = "# AdminPanel deploy on push"
HOME = os.path.expanduser("~")
BASE = os.path.join(HOME, ".local/share/adminpanel-deploy")
ENV = {"HOME": HOME, "LC_ALL": "C.UTF-8", "LANGUAGE": "C", "GIT_TERMINAL_PROMPT": "0", "GIT_EDITOR": "true",
       "PATH": HOME + "/.local/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin",
       **{k: os.environ[k] for k in ("USER", "LOGNAME", "SHELL") if k in os.environ}}


def out(d, code=0):
    print(json.dumps(d))
    sys.exit(code)


def refuse(msg):
    out({"error": msg}, 2)


def id_of(root):
    return hashlib.sha256(f"{os.getuid()}:{root}".encode()).hexdigest()[:16]


def path(i, end):
    return os.path.join(BASE, i + end)


def load(p, otherwise):
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return otherwise


def save(p, text):
    tmp = f"{p}.{os.getpid()}.new"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, p)


def lock(i):
    """An open file holding the lock of one deploy, or None while a run is going on."""
    f = open(path(i, ".lock"), "a")
    try:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return f
    except OSError:
        f.close()
        return None


def git(root, *args, timeout=300):
    try:
        r = subprocess.run(["git", "-C", root, *args], env=ENV, stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace", timeout=timeout)
    except subprocess.TimeoutExpired:
        return 124, "", "it took too long"
    except OSError as e:
        return 127, "", str(e)
    return r.returncode, r.stdout.strip(), r.stderr.strip()


# ---------------- the crontab ----------------
def crontab(on):
    """Puts the one line in the account's crontab, or takes it out; every other line stays as it is."""
    try:
        r = subprocess.run(["crontab", "-l"], env=ENV, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30)
    except OSError:
        refuse("cron is not installed on this server, so nothing can start by itself. Install it in the Terminal: sudo apt install cron (Fedora: sudo dnf install cronie)")
    if r.returncode and "no crontab for" not in r.stderr:
        refuse("This account's crontab could not be read: " + (r.stderr.strip()[:200] or "no reason given"))
    lines = r.stdout.splitlines() if not r.returncode else []
    rest = [x for x in lines if not x.endswith(MARK)]
    line = "* * * * * /usr/bin/python3 -I " + shlex.quote(os.path.join(BASE, "run.py")).replace("%", "\\%") + " tick >/dev/null 2>&1 " + MARK
    new = rest + ([line] if on else [])
    if new == lines:
        return
    w = subprocess.run(["crontab", "-"], env=ENV, input="".join(x + "\n" for x in new), capture_output=True, text=True, timeout=30)
    if w.returncode:
        refuse("This account's crontab could not be changed: " + (w.stderr.strip()[:200] or "no reason given"))


def configs():
    try:
        names = sorted(os.listdir(BASE))
    except OSError:
        return []
    got = [load(os.path.join(BASE, n), None) for n in names if re.fullmatch(r"[0-9a-f]{16}\.json", n)]
    return [c for c in got if isinstance(c, dict) and c.get("root")]


# ---------------- a check, and a run ----------------
def note(i, st, run):
    """A finished run into the history, newest first; the output of those dropped goes."""
    st["runs"] = [run] + st.get("runs", [])
    for old in st["runs"][KEEP:]:
        if old.get("log"):
            try:
                os.remove(path(i, f"-{int(old['t'])}.log"))
            except OSError:
                pass
    st["runs"] = st["runs"][:KEEP]
    st.pop("pending", None)
    st.pop("now", None)
    save(path(i, ".state"), json.dumps(st))
    tell(i, run["root"], "deployed " + run["to"][:7] if run["ok"] else "failed: " + run["why"], "ok" if run["ok"] else run["step"], run["to"])


def tell(i, root, text, step, to=""):
    """One line in the journal."""
    line = " ".join(f"{root[:300]}: {text[:300]}".split()) + f" [{i} {step} {to[:12] or '-'}]"
    try:
        subprocess.run(["logger", "-t", "adminpanel-deploy", "--", line], env=ENV, stdin=subprocess.DEVNULL, capture_output=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        pass


def reached(i, st, root, ok):
    """Whether the remote answered: told once when it has not for AWAY seconds, and once when it does again."""
    if ok:
        st["reached"] = int(time.time())
        st.pop("away", None)
        if st.pop("away_told", None):
            tell(i, root, "the remote can be reached again", "back")
        return
    st.setdefault("away", int(time.time()))
    if time.time() - st["away"] >= AWAY and not st.get("away_told"):
        st["away_told"] = True
        tell(i, root, "the remote can't be reached: " + st["fetch"], "away")


def blocked(i, st, root, to, why):
    """Something in the way of pulling: recorded once for the same commit and reason."""
    last = (st.get("runs") or [{}])[0]
    if last.get("why") == why and last.get("to") == to:
        save(path(i, ".state"), json.dumps(st))
        return
    note(i, st, {"t": int(time.time()), "root": root, "from": "", "to": to, "subject": "", "ok": False, "step": "pull", "why": why, "seconds": 0, "log": False, "by": "check"})


def command(cfg, f, extra):
    """The command, its output into f (up to LOG_MOST): (exit status, why it was stopped)."""
    sh = "/bin/bash" if os.path.exists("/bin/bash") else "/bin/sh"
    p = subprocess.Popen([sh, "-c", cfg["command"]], cwd=cfg["root"], env={**ENV, **extra}, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                         stderr=subprocess.STDOUT, start_new_session=True)
    end, size, stopped = time.time() + cfg["minutes"] * 60, 0, ""
    os.set_blocking(p.stdout.fileno(), False)
    done = 0
    while True:
        data = p.stdout.read(65536)
        if data:
            if size < LOG_MOST:
                f.write(data[:LOG_MOST - size])
                f.flush()
                if size + len(data) > LOG_MOST:
                    f.write(b"\n[more output than is kept]\n")
            size += len(data)
            continue
        if data == b"":
            break
        if p.poll() is not None:                     # ended; what it left running in the background may hold its output open
            done += 1
            if done > 5:
                break
        if time.time() > end and not stopped:
            stopped = f"It ran longer than {cfg['minutes']} minutes, so it was stopped"
            for s in (signal.SIGTERM, signal.SIGKILL):
                try:
                    os.killpg(p.pid, s)
                except OSError:
                    break
                time.sleep(3)
        time.sleep(0.2)
    return p.wait(), stopped


def deploy(i, cfg, st, old, new, by):
    t = int(time.time())
    while os.path.exists(path(i, f"-{t}.log")):
        t += 1
    _, subject, _ = git(cfg["root"], "log", "-1", "--format=%s", new)
    run = {"t": t, "root": cfg["root"], "from": old, "to": new, "subject": subject[:200], "ok": True, "step": "", "why": "", "seconds": 0, "log": True, "by": by}
    st["now"] = {"t": t, "to": new, "subject": run["subject"]}
    save(path(i, ".state"), json.dumps(st))
    begin = time.time()
    fd = os.open(path(i, f"-{t}.log"), os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb", buffering=0) as f:
        say = lambda x: f.write((x + "\n").encode())
        if old != new:
            _, names, _ = git(cfg["root"], "diff", "--stat=100", old, new)
            say(f"Pulled {old[:7]} to {new[:7]}\n{names[-4000:]}\n")
        if cfg["command"]:
            say("$ " + cfg["command"])
            code, stopped = command(cfg, f, {"DEPLOY_OLD": old, "DEPLOY_NEW": new, "DEPLOY_BRANCH": cfg["branch"]})
            if code or stopped:
                run.update(ok=False, step="command", why=stopped or f"The command ended with status {code}")
                say("\n" + run["why"])
        if run["ok"] and cfg["service"]:
            say(f"$ systemctl restart {cfg['service']}")
            sc = cfg.get("systemctl") or "/usr/bin/systemctl"
            try:
                r = subprocess.run(["sudo", "-n", sc, "restart", cfg["service"]], env=ENV, stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace", timeout=180)
                why = r.stderr.strip()[:300] if r.returncode else ""
                if r.returncode:
                    why = f"{cfg['service']} did not restart: " + (why or f"status {r.returncode}")
                else:
                    time.sleep(5)
                    r = subprocess.run([sc, "is-active", cfg["service"]], env=ENV, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30)
                    if r.returncode:
                        why = f"{cfg['service']} was restarted but is {r.stdout.strip() or 'not running'} 5 seconds later. Its log is on the Logs page."
            except (OSError, subprocess.SubprocessError) as e:
                why = f"{cfg['service']} did not restart: {str(e)[:200]}"
            if why:
                run.update(ok=False, step="service", why=why)
            say(why or f"{cfg['service']} is running")
    run["seconds"] = int(time.time() - begin)
    note(i, st, run)


def check(i, by="check", again=False):
    """Looks for new commits and deploys them; again: the command and the restart, also without any."""
    cfg = load(path(i, ".json"), None)
    if not cfg:
        return
    held = lock(i)
    if held is None:
        return
    st = load(path(i, ".state"), {})
    st["checked"] = int(time.time())
    st.pop("now", None)
    root = cfg["root"]
    _, head, err = git(root, "rev-parse", "HEAD")
    if not head:
        return blocked(i, st, root, "", "Git can't read the repository: " + (err.splitlines() or ["no reason given"])[0][:200])
    if st.get("pending") == head:                    # cut off between the pull and the end of the command
        return deploy(i, cfg, st, st.get("pending_from") or head, head, "cut off, so run again")
    _, branch, _ = git(root, "symbolic-ref", "--quiet", "--short", "HEAD")
    if branch != cfg["branch"]:
        return blocked(i, st, root, "", f"Not pulled: the branch checked out is {branch or 'none'}, not {cfg['branch']}")
    _, gd, _ = git(root, "rev-parse", "--absolute-git-dir")
    if any(os.path.exists(os.path.join(gd, x)) for x in ("MERGE_HEAD", "rebase-merge", "rebase-apply", "CHERRY_PICK_HEAD", "REVERT_HEAD")):
        return blocked(i, st, root, "", "Not pulled: a merge or rebase is not finished")
    code, _, err = git(root, "fetch", "--quiet", "--no-recurse-submodules")
    said = "; ".join(re.sub(r"([A-Za-z][A-Za-z0-9+.-]*://)[^/@\s]+@", r"\1", x) for x in err.splitlines() if x.strip())[:300]
    st["fetch"] = "" if code == 0 else said or "no reason given"
    reached(i, st, root, code == 0)
    if code and not again:                                  # the remote can't be reached: shown as such, not a failed run each time
        return save(path(i, ".state"), json.dumps(st))
    code, new, _ = git(root, "rev-parse", "--verify", "--quiet", "@{upstream}")
    if code:
        return blocked(i, st, root, "", f"Not pulled: {branch} does not follow a branch of a remote any more")
    _, behind, _ = git(root, "rev-list", "--count", "HEAD..@{upstream}")
    if behind not in ("", "0"):
        st["pending"], st["pending_from"] = new, head
        save(path(i, ".state"), json.dumps(st))
        code, _, err = git(root, "-c", "submodule.recurse=false", "merge", "--ff-only", "--quiet", "@{upstream}")
        if code:
            st.pop("pending", None)
            low = err.lower()
            return blocked(i, st, root, new, "Not pulled: it would write over changes that are not committed" if "would be overwritten" in low else
                           "Not pulled: this server and the remote both have new commits, so they need a merge" if "fast-forward" in low or "diverg" in low else
                           "Not pulled: " + ("; ".join(x for x in err.splitlines() if not x.startswith("hint:"))[:300] or "Git did not say why"))
        return deploy(i, cfg, st, head, new, by)
    if again:
        st["pending"], st["pending_from"] = head, head
        return deploy(i, cfg, st, head, head, by)
    last = (st.get("runs") or [{}])[0]
    if last.get("step") == "pull" and not last.get("ok") and not last.get("cleared"):       # 7.9.127: what was in the way is gone
        last["cleared"] = True
        tell(i, root, "nothing is in the way of pulling any more", "ok", head)
    save(path(i, ".state"), json.dumps(st))


def spawn(*args):
    subprocess.Popen(["/usr/bin/python3", "-I", os.path.join(BASE, "run.py"), *args], env=ENV, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL, start_new_session=True, cwd="/")


def tick():
    for c in configs():
        i = id_of(c["root"])
        st = load(path(i, ".state"), {})
        if c.get("on") and time.time() - st.get("checked", 0) >= c["every"] * 60 - 20:
            spawn("check", i)


# ---------------- what the panel asks ----------------
def write_self(src):
    os.makedirs(BASE, mode=0o700, exist_ok=True)
    os.chmod(BASE, 0o700)
    text = base64.b64decode(src).decode()
    try:
        with open(os.path.join(BASE, "run.py"), encoding="utf-8") as f:
            if f.read() == text:
                return
    except OSError:
        pass
    save(os.path.join(BASE, "run.py"), text)


def main():
    a = sys.argv[1:]
    if a[:1] == ["tick"]:
        return tick()
    if a[:1] == ["check"] and len(a) >= 2 and re.fullmatch(r"[0-9a-f]{16}", a[1]):
        return check(a[1], "check" if len(a) == 2 else "Run now" if a[2] == "now" else "Run again", len(a) > 2 and a[2] == "again")
    if a[:1] == ["get"]:
        i = id_of(a[1])
        st = load(path(i, ".state"), {})
        cfg = load(path(i, ".json"), None)
        held = lock(i) if cfg else None
        busy = bool(cfg) and held is None
        r = subprocess.run(["crontab", "-l"], env=ENV, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30) if cfg else None
        cron = bool(r) and any(x.endswith(MARK) and not x.lstrip().startswith("#") for x in r.stdout.splitlines())
        daemon = subprocess.run(["pgrep", "-x", "cron|crond"], capture_output=True).returncode == 0
        try:
            with open(os.path.join(BASE, "run.py"), "rb") as f:
                prog = hashlib.sha256(f.read()).hexdigest()
        except OSError:
            prog = ""
        return out({"id": i, "uid": os.getuid(), "prog": prog, "away": bool(st.get("away_told")), "deploy": cfg, "runs": st.get("runs", []), "checked": st.get("checked", 0), "reached": st.get("reached", 0), "fetch": st.get("fetch", ""),
                    "busy": busy, "now": st.get("now") if busy else None, "cron": cron and daemon, "daemon": daemon})
    if a[:1] == ["refresh"]:                         # 7.9.127: the kept program as this panel has it
        write_self(a[1])
        return out({"ok": True})
    if a[:1] == ["gone"]:                            # deploys whose folder is not there any more
        return out({"gone": [{"root": c["root"], "service": c.get("service", "")} for c in configs() if not os.path.isdir(c["root"])]})
    if a[:1] == ["set"]:
        cfg = json.loads(a[2])
        i = id_of(cfg["root"])
        write_self(a[1])
        before = load(path(i, ".json"), None)
        save(path(i, ".json"), json.dumps(cfg))
        try:
            crontab(any(c.get("on") for c in configs()))
        except SystemExit:
            save(path(i, ".json"), json.dumps(before)) if before else os.remove(path(i, ".json"))
            raise
        st = load(path(i, ".state"), {})
        if cfg["on"] and not (before or {}).get("on"):
            st["checked"] = int(time.time())         # switched on: the first look comes after one whole interval
            save(path(i, ".state"), json.dumps(st))
        return out({"ok": True, "id": i})
    if a[:1] == ["remove"]:
        i = id_of(a[1])
        if not load(path(i, ".json"), None):
            refuse("There is no deploy here")
        held = lock(i)
        if held is None:
            refuse("A run is going on. Wait until it has finished.")
        os.remove(path(i, ".json"))
        crontab(any(c.get("on") for c in configs()))
        for n in os.listdir(BASE):
            if n.startswith(i):
                os.remove(os.path.join(BASE, n))
        return out({"ok": True})
    if a[:1] == ["start"]:
        i = id_of(a[2])
        if not load(path(i, ".json"), None):
            refuse("There is no deploy here")
        held = lock(i)
        if held is None:
            refuse("A run is going on already")
        held.close()
        write_self(a[1])
        spawn("check", i, a[3])
        return out({"ok": True})
    if a[:1] == ["log"] and a[2].isdigit():
        try:
            with open(path(id_of(a[1]), f"-{a[2]}.log"), encoding="utf-8", errors="replace") as f:
                return out({"log": f.read(LOG_MOST + 10000)})
        except OSError:
            refuse("The output of that run is not kept any more")
    refuse("Not something this does")


if __name__ == "__main__":
    main()
