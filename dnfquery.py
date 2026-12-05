"""dnf for the Software updates and Packages pages on Fedora and the RHEL family (7.3.0).

The pages ask the same questions as on Debian (what can be upgraded, which of those are security fixes, what would
installing or removing a package bring in or take away), and this answers them with dnf, in the same shapes. It runs as
root through the update helper (`sudo adminpanel-apt query ...`), because dnf keeps its package lists in root's cache;
everything here only looks (-C: from the cache, --assumeno: never changes anything), except `mark-reboot`, which
writes the restart flag after a job. Standard library only, so `python3 -I /opt/adminpanel/dnfquery.py` runs on its own.

  list                      JSON: the upgradable packages, which are security fixes, the age of the package lists
  search TERM...            JSON: packages whose name or summary matches
  plan install|remove NAME  JSON: what that change would install and remove (dnf's own dry run)
  check install|remove NAME exit 0 if the change may start; else exit 4 and the reason (used by adminpanel-apt)
  self                      JSON: the newest AdminPanel the adminpanel repository offers (7.8.0), from dnf's cache
  mark-reboot               after a job: dnf needs-restarting -r; writes /run/reboot-required(.pkgs) as Ubuntu does,
                            so every page that knows Ubuntu's flag sees it, or removes them when no restart is needed.
                            7.9.1: dnf is asked with every repository off (on first use dnf 5 otherwise downloads
                            ~80 MB of metadata it does not need, and timed out); if it cannot answer, the same check
                            is made with rpm: a core package installed after the machine started.

The flag files are Debian's convention; nothing else writes them on Fedora, so the panel owns them there."""
import json, os, re, subprocess, sys, time
from pathlib import Path

DNF = "/usr/bin/dnf"
RPM = "/usr/bin/rpm"
ENV = {"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LC_ALL": "C", "COLUMNS": "250", "LANG": "C"}
NAME_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9+._-]{1,99}")
TERM_RE = re.compile(r"[A-Za-z0-9 .+_-]{2,40}")
ARCHES = {"noarch", "x86_64", "aarch64", "i686", "i386", "ppc64le", "s390x", "armv7hl", "riscv64", "src"}
CACHES = (Path("/var/cache/libdnf5"), Path("/var/cache/dnf"))
FLAG = Path("/run/reboot-required")
PKGS = Path("/run/reboot-required.pkgs")
MAX_RESULTS = 60
# Never removed by the panel, also not as a side effect of removing something else (the check is on dnf's dry run).
PROTECTED = re.compile(
    r"^(adminpanel|sudo|openssh|openssh-server|openssh-clients|nginx|nginx-core|nginx-filesystem|systemd|systemd-udev|"
    r"systemd-libs|systemd-pam|dnf|dnf5|dnf-data|libdnf.*|python3-dnf|python3-libdnf.*|python3|python3-libs|rpm|"
    r"rpm-libs|glibc|glibc-common|bash|coreutils|filesystem|setup|shadow-utils|util-linux|NetworkManager|firewalld|"
    r"selinux-policy.*|policycoreutils|kernel|kernel-core|kernel-modules.*|grub2-.*|shim-.*|dracut|fedora-release.*|"
    r"fedora-repos|redhat-release.*|almalinux-release.*|rocky-release.*|centos-stream-release|cloud-init|polkit|dbus|"
    r"dbus-broker|crypto-policies)$")
HEADER = re.compile(r"^(installing|upgrading|updating|reinstalling|removing|erasing|downgrading)"
                    r"( (dependencies|weak dependencies|dependent packages|unused dependencies|group/module packages))?$")
SECTION = {"installing": "add", "upgrading": "upgrade", "updating": "upgrade", "reinstalling": "upgrade",
           "removing": "remove", "erasing": "remove", "downgrading": "downgrade"}
# 7.9.1: the packages after whose update dnf's needs-restarting -r says to restart (dnf 4 and 5 use this list)
NEED_REBOOT = ("kernel", "kernel-core", "kernel-rt", "glibc", "linux-firmware", "systemd", "dbus", "dbus-broker",
               "dbus-daemon", "microcode_ctl", "zlib", "zlib-ng-compat")
SIZE = re.compile(r"^(After this operation|Installed size|Freed space|Total size|Total download size)\b")


def split_na(token):
    """("name", "arch") from "name.arch", or None."""
    name, dot, arch = token.rpartition(".")
    if dot and arch in ARCHES and NAME_RE.fullmatch(name):
        return name, arch
    return None


def parse_check_update(text):
    """[(name, arch, version, repo)] from `dnf check-update` (dnf 4 and dnf 5). A long name may sit alone on its line."""
    out, pending = [], None
    for line in text.splitlines():
        t = line.split()
        if not t:
            continue
        if line.startswith(("Obsoleting", "Security:", "Last metadata")):
            if line.startswith("Obsoleting"):
                break
            continue
        if pending and len(t) >= 2 and not split_na(t[0]):
            out.append((pending[0], pending[1], t[0], t[1]))
            pending = None
            continue
        pending = None
        na = split_na(t[0])
        if na and len(t) >= 3:
            out.append((na[0], na[1], t[1], t[2]))
        elif na and len(t) == 1:
            pending = na
    return out


def parse_updateinfo(text):
    """The package names-with-versions that a security advisory covers, from `dnf updateinfo list` (each a token like
    name-1.2-3.fc43.x86_64, perhaps with an epoch)."""
    out = set()
    for line in text.splitlines():
        for tok in line.split():
            n, dot, arch = tok.rpartition(".")
            if dot and arch in ARCHES and "-" in n:
                out.add(n)
    return out


def is_security(name, version, covered):
    v = version.split(":", 1)[-1]
    for c in covered:
        if c.startswith(name + "-") and (v in c or c[len(name) + 1:].split(":", 1)[-1].startswith(v)):
            return True
    return False


def parse_transaction(text):
    """{"add", "upgrade", "remove", "downgrade": [names], "size": "..."} from dnf's transaction table (--assumeno)."""
    out = {"add": [], "upgrade": [], "remove": [], "downgrade": [], "size": ""}
    cur, cont = None, False
    for line in text.splitlines():
        if not line.strip():
            continue
        if not line[0].isspace():
            h = line.strip().rstrip(":").strip().lower()
            m = HEADER.fullmatch(h)
            cur = SECTION[m.group(1)] if m else None
            cont = False
            if SIZE.match(line.strip()) and not out["size"]:
                out["size"] = line.strip()[:120]
            continue
        if cur is None:
            continue
        t = line.split()
        if cont:                          # the rest of a long name's line
            cont = False
            continue
        if t[0].lower() in ("replacing", "obsoleting"):
            continue
        if len(t) == 1:
            cont = True
        if NAME_RE.fullmatch(t[0]) and t[0] not in out[cur]:
            out[cur].append(t[0])
    return out


def parse_search(text):
    """[(name, summary)] from `dnf search` (dnf 4: "name.arch : summary"; dnf 5: " name.arch<TAB>summary")."""
    out, seen = [], set()
    for line in text.splitlines():
        if not line.strip() or line.lstrip().startswith(("=", "Matched", "Last metadata")):
            continue
        if " : " in line:
            left, _, summary = line.partition(" : ")
        else:
            p = line.strip().split(None, 1)
            left, summary = p[0], (p[1] if len(p) > 1 else "")
        na = split_na(left.strip())
        if na and na[0] not in seen:
            seen.add(na[0])
            out.append((na[0], summary.strip()[:160]))
    return out


def parse_needs_restarting(text):
    return sorted({l.strip()[2:].strip() for l in text.splitlines() if l.strip().startswith("* ") and NAME_RE.fullmatch(l.strip()[2:].strip())})


def _run(args, timeout=180):
    try:
        return subprocess.run(args, capture_output=True, encoding="utf-8", errors="replace", timeout=timeout,
                              env=ENV, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(args, 124, "", "dnf took too long to answer")


# 7.9.2: what the pages say when dnf has no package lists yet, or another dnf holds its lock
NO_LISTS = "dnf has no package lists yet. Press Check for updates on the Software updates page to fetch them."
BUSY = "Another program is using dnf right now (see the box on the Software updates page). Try again when it has finished."
QUICK = 25                   # seconds: a read from dnf's cache takes a few; longer means it waits for the lock


def why_failed(r, default):
    """dnf's reason in the pages' words: no lists yet, dnf busy, or dnf's own first error line."""
    text = (r.stdout or "") + (r.stderr or "")
    if "no cache for repositor" in text.lower() or "cache-only enabled but no cache" in text.lower():
        return NO_LISTS
    if r.returncode == 124:
        return BUSY
    return first_error(text) or default


def cache_age(now=None):
    """Seconds since dnf last fetched or checked its package lists. 7.9.1: dnf 5 rewrites repomd.xml only when the
    repository changed; each check updates the repository's attrs folder instead. 7.9.2: repomd.xml is written when
    a download starts, so the newest of the repository's metadata and solv files counts (written at its end)."""
    newest = 0
    for c in CACHES:
        try:
            for p in (list(c.glob("*/repodata/*")) + list(c.glob("*/solv/*")) + list(c.glob("*/attrs"))
                      + list(c.glob("*/attrs/*"))):
                newest = max(newest, p.stat().st_mtime)
        except OSError:
            continue
    return int((now or time.time()) - newest) if newest else None


def installed_versions(names):
    """{name: version} of the installed packages (the newest, for the kernel and other install-only packages)."""
    if not names:
        return {}
    r = _run([RPM, "-q", "--qf", "%{NAME}\t%{EPOCHNUM}:%{VERSION}-%{RELEASE}\n", "--"] + sorted(names), 60)
    out = {}
    for line in r.stdout.splitlines():
        p = line.split("\t")
        if len(p) == 2 and p[0] in names:
            out[p[0]] = p[1][2:] if p[1].startswith("0:") else p[1]
    return out


def first_error(text):
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    for i, s in enumerate(lines):
        if s.startswith(("Error", "No match", "Failed to resolve", "Problem", "No package", "Cannot", "Argument")):
            # 7.9.1: dnf 5 says "Failed to resolve the transaction:" and gives the reason on the next line
            if s.endswith(":") and i + 1 < len(lines) and lines[i + 1].startswith("Problem"):
                return lines[i + 1][:300]
            return s[:300]
    return ""


def upgradable():
    # 7.9.2: a short limit. With another dnf waiting at its question, check-update waited for the lock, every
    # request ran into nginx's 60 s limit (504) and left one more check-update waiting.
    r = _run([DNF, "-q", "-C", "check-update"], QUICK)
    if r.returncode not in (0, 100):
        return {"packages": [], "cache_age": cache_age(), "error": why_failed(r, NO_LISTS)}
    rows = parse_check_update(r.stdout)
    sec = _run([DNF, "-q", "-C", "updateinfo", "list", "--updates", "--security"], QUICK)
    covered = parse_updateinfo(sec.stdout) if sec.returncode == 0 else set()
    old = installed_versions({n for n, _, _, _ in rows})
    pk, seen = [], set()
    for name, arch, ver, repo in rows:
        if name in seen:
            continue
        seen.add(name)
        pk.append({"name": name, "suite": repo, "new": ver.split(":", 1)[-1] if ver.startswith("0:") else ver,
                   "old": old.get(name, ""), "security": is_security(name, ver, covered)})
    return {"packages": pk, "cache_age": cache_age(), "error": ""}


def search(term):
    if not TERM_RE.fullmatch(term.strip()):
        return {"error": "Search for 2 to 40 letters, digits, spaces or . + _ -", "results": []}
    r = _run([DNF, "-q", "-C", "search", "--"] + term.split(), QUICK)
    found = parse_search(r.stdout)
    err = why_failed(r, "")                  # 7.9.2: no lists yet, or dnf busy, said so instead of an empty list
    if not found and r.returncode not in (0, 1) or not found and err and "No match" not in err:
        return {"error": err or "dnf could not search. Press Check for updates first.", "results": []}
    return {"error": "", "results": [{"name": n, "summary": s} for n, s in found[:MAX_RESULTS]], "capped": len(found) >= MAX_RESULTS}


def plan(action, name):
    if action not in ("install", "remove") or not NAME_RE.fullmatch(name):
        return {"error": "That is not a valid package name"}
    r = _run([DNF, "-C", "--assumeno", action, "--", name], QUICK)
    t = parse_transaction(r.stdout)
    if not t["size"]:                    # 7.9.1: dnf 5 writes "After this operation, ..." to stderr
        t["size"] = next((l.strip()[:120] for l in r.stderr.splitlines() if SIZE.match(l.strip())), "")
    if not any(t[k] for k in ("add", "upgrade", "remove", "downgrade")):
        text = r.stdout + "\n" + r.stderr
        if "Nothing to do" in text or "already installed" in text:
            return {"error": f"{name} is already installed" if action == "install" else f"{name} is not installed"}
        return {"error": why_failed(r, f"dnf cannot {action} {name}")}
    return {"error": "", "action": action, "name": name, "add": (t["add"] + t["upgrade"])[:100],
            "remove": t["remove"][:100], "downgrade": t["downgrade"][:100], "size": t["size"]}


def check(action, name):
    """None if the change may start, or why not."""
    p = plan(action, name)
    if p.get("error"):
        return p["error"]
    if action == "install" and (p["remove"] or p["downgrade"]):
        return f"Installing {name} would remove or downgrade other packages, so it was not started"
    if action == "remove":
        for x in [name] + p["remove"]:
            if PROTECTED.match(x):
                return (f"{name} is needed by this machine. Not started." if x == name
                        else f"Removing {name} would also remove {x}, which this machine needs. Not started.")
    return None


def own_candidate():
    """7.8.0: {"candidate": "X.Y.Z" or ""} from the AdminPanel repository, in dnf's cache (-C: no download)."""
    r = _run([DNF, "-q", "-C", "repoquery", "--repo", "adminpanel", "--qf", "%{version}\n", "adminpanel"], 60)
    vs = [v.strip() for v in r.stdout.splitlines() if re.fullmatch(r"\d+\.\d+\.\d+", v.strip())]
    vs.sort(key=lambda v: tuple(int(x) for x in v.split(".")))
    return {"candidate": vs[-1] if vs else ""}


def boot_time():
    try:
        for line in open("/proc/stat"):
            if line.startswith("btime "):
                return int(line.split()[1])
    except (OSError, ValueError, IndexError):
        pass
    return None


def rpm_needs_restart():
    """7.9.1: needs-restarting -r without dnf: (1, [names]) when a core package was installed after the machine
    started, (0, []) when none was, or (None, []) when it cannot be told."""
    boot = boot_time()
    if boot is None:
        return None, []
    r = _run([RPM, "-q", "--qf", "%{NAME}\t%{INSTALLTIME}\n", "--"] + list(NEED_REBOOT), 60)
    seen, newer = False, set()
    for line in r.stdout.splitlines():
        p = line.split("\t")
        if len(p) == 2 and p[0] in NEED_REBOOT and p[1].isdigit():
            seen = True
            if int(p[1]) > boot:
                newer.add(p[0])
    if not seen:
        return None, []
    return (1, sorted(newer)) if newer else (0, [])


def mark_reboot():
    r = _run([DNF, "-q", "--disablerepo=*", "needs-restarting", "-r"], 60)
    rc, pkgs = r.returncode, parse_needs_restarting(r.stdout)
    if rc not in (0, 1):
        rc, pkgs = rpm_needs_restart()
    if rc == 1:
        if not FLAG.exists():
            FLAG.write_text("*** System restart required ***\n")
        PKGS.write_text("".join(p + "\n" for p in pkgs))
        for p in (FLAG, PKGS):
            os.chmod(p, 0o644)
        return "restart needed: " + (", ".join(pkgs) or "yes")
    if rc == 0:
        for p in (FLAG, PKGS):
            try:
                p.unlink()
            except OSError:
                pass
        return "no restart needed"
    return "could not tell whether a restart is needed"


def main(argv):
    if not argv:
        print(__doc__.split("\n\n")[1], file=sys.stderr)
        return 2
    cmd, rest = argv[0], argv[1:]
    if cmd == "list" and not rest:
        print(json.dumps(upgradable()))
    elif cmd == "search" and rest:
        print(json.dumps(search(" ".join(rest))))
    elif cmd == "plan" and len(rest) == 2:
        print(json.dumps(plan(rest[0], rest[1])))
    elif cmd == "check" and len(rest) == 2:
        why = check(rest[0], rest[1])
        if why:
            print(why, file=sys.stderr)
            return 4
    elif cmd == "self" and not rest:
        print(json.dumps(own_candidate()))
    elif cmd == "mark-reboot" and not rest:
        print(mark_reboot())
    else:
        print("usage: dnfquery.py list | search TERM | plan|check install|remove NAME | mark-reboot", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
