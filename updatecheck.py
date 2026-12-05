"""Is a newer AdminPanel out? (6.51.0)  GET /api/selfupdate, POST /api/selfupdate/check, PUT /api/selfupdate/settings,
and for the phone GET /api/mobile/v1/panel-update.

It only looks and tells; it never installs anything by itself.

Two places are asked:
  * apt, locally: `apt-cache policy adminpanel` shows the version apt would install (the Candidate). On a server that has
    the AdminPanel APT repository added, a newer Candidate means `sudo apt upgrade` (or Upgrade all on the Software
    updates page) brings it. Nothing goes over the network for this; it reflects the last `apt update`.
  * GitHub, over the network: the latest release of kofas3690/AdminPanel, from one fixed https address
    (api.github.com/repos/kofas3690/AdminPanel/releases/latest). No redirects are followed, the answer is capped, and
    only a version like v6.51.0 is taken from it; the release page link is used only if it is on that project's
    releases page. An administrator can switch this part off (Software updates page); apt is still read.

Every 12 hours, and when an administrator presses Check now (at most every 30 seconds). When a newer version is
found for the first time, one info alert is recorded (type panel_update), so phones see it in Alerts too.

Release notes (6.59.0): GET /api/selfupdate/releases. With GitHub switched on, each check also reads the newest 10
releases (one more fixed address, .../releases?per_page=10; no drafts or pre-releases, each text capped), so the
Software updates page can show what is new since this server's version before anyone updates. This server's own
version's notes come from the RELEASE_NOTES.md the package installs. All of it is shown as plain text, never as HTML.

7.3.1, Fedora and the RHEL family: rpm says what is installed, and the way to update is the release's .rpm with
`sudo dnf upgrade`. 7.8.0: when the AdminPanel dnf repository is set up (/etc/yum.repos.d, section [adminpanel]), dnf
is asked for its newest version (through the update helper, from dnf's cache), and the way is `sudo dnf upgrade`."""
import json, os, re, ssl, subprocess, threading, time, urllib.error, urllib.request
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
import store
from audit import audit
from auth import current_user
from fleet import own_version
from mobileapi import router as v1, reply, require

router = APIRouter(prefix="/api/selfupdate")
REPO = "kofas3690/AdminPanel"
API = f"https://api.github.com/repos/{REPO}/releases/latest"
LIST = f"https://api.github.com/repos/{REPO}/releases?per_page=10"
NOTES = ("/usr/share/adminpanel/RELEASE_NOTES.md", os.path.join(os.path.dirname(os.path.abspath(__file__)), "RELEASE_NOTES.md"))
NOTE_MAX = 8000                  # characters of one release's notes
LIST_MAX = 1024 * 1024
PAGE = f"https://github.com/{REPO}/releases"
EVERY = 12 * 3600
FIRST = 120                      # the first check, a little after start-up
MIN_GAP = 30                     # Check now, at most this often
MAX_BYTES = 256 * 1024
VER_RE = re.compile(r"^v?(\d{1,4}\.\d{1,4}\.\d{1,4})$")
state = store.PersistentDict("selfupdate")
_lock = threading.Lock()


def vkey(v):
    m = VER_RE.match(v or "")
    return tuple(int(x) for x in m.group(1).split(".")) if m else None


def enabled():
    return state.get("enabled", True) is not False


def _fedora():
    try:
        import osfamily
        return osfamily.family() == "fedora"
    except Exception:
        return False


YUM_REPOS = Path("/etc/yum.repos.d")


def dnf_repo_set_up():
    """7.8.0: is the AdminPanel dnf repository set up here (a [adminpanel] section in /etc/yum.repos.d)?"""
    try:
        for f in YUM_REPOS.glob("*.repo"):
            try:
                if "[adminpanel]" in f.read_text(errors="replace"):
                    return True
            except OSError:
                continue
    except OSError:
        pass
    return False


def apt_info():
    """What apt knows: installed, candidate, and whether any network repository offers adminpanel."""
    if _fedora():                          # 7.3.1: no dnf repository yet; rpm says what is installed
        try:
            r = subprocess.run(["rpm", "-q", "--qf", "%{VERSION}", "adminpanel"], capture_output=True, text=True, timeout=20,
                               env={"LC_ALL": "C", "PATH": "/usr/bin:/bin"})
        except (OSError, subprocess.SubprocessError):
            return {"ok": False}
        v = r.stdout.strip() if r.returncode == 0 else ""
        repo = dnf_repo_set_up()
        cand = ""
        if repo:                           # 7.8.0
            try:
                import updates
                c = str(updates.query("self").get("candidate") or "")
                cand = c if vkey(c) else ""
            except Exception:
                cand = ""
        return {"ok": True, "installed": v if vkey(v) else "", "candidate": cand, "repository": repo,
                "origins": ["adminpanel"] if repo else []}
    try:
        r = subprocess.run(["apt-cache", "policy", "adminpanel"], capture_output=True, text=True, timeout=20,
                           env={"LC_ALL": "C", "PATH": "/usr/bin:/bin"})
        out = r.stdout
    except (OSError, subprocess.SubprocessError):
        return {"ok": False}
    inst = re.search(r"^\s*Installed:\s*(\S+)", out, re.M)
    cand = re.search(r"^\s*Candidate:\s*(\S+)", out, re.M)
    origins = sorted(set(re.findall(r"^\s+\d+\s+(https?://\S+)", out, re.M)))[:5]
    c = cand.group(1) if cand else ""
    return {"ok": True, "installed": inst.group(1) if inst else "", "candidate": c if vkey(c) else "",
            "repository": bool(origins), "origins": origins}


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


def _get(url, cap):
    """The body of a fixed GitHub address (no redirects, capped), or {"error"}."""
    req = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json", "User-Agent": "AdminPanel-update-check",
                                               "X-GitHub-Api-Version": "2022-11-28"})
    opener = urllib.request.build_opener(_NoRedirect, urllib.request.HTTPSHandler(context=ssl.create_default_context()))
    try:
        with opener.open(req, timeout=15) as r:              # nosec B310: a fixed https address
            body = r.read(cap + 1)
    except urllib.error.HTTPError as e:
        return {"error": f"GitHub answered {e.code}"}
    except (OSError, ValueError, ssl.SSLError):
        return {"error": "Could not reach GitHub (no internet from this server, or blocked)"}
    if len(body) > cap:
        return {"error": "GitHub's answer was too large"}
    return {"body": body}


def _clean_text(t, n=NOTE_MAX):
    """Plain text only: no control characters except newlines and tabs, at most n characters."""
    if not isinstance(t, str):
        return ""
    t = re.sub(r"[\x00-\x08\x0b-\x1f\x7f]", "", t.replace("\r\n", "\n"))
    return t if len(t) <= n else t[:n].rstrip() + "\n\n(The rest is on the release page.)"


def parse_releases(body):
    """GitHub's list of releases -> [{"version", "published", "url", "notes"}], newest version first."""
    try:
        d = json.loads(body)
    except (ValueError, TypeError):
        return []
    out, seen = [], set()
    for x in d if isinstance(d, list) else []:
        if not isinstance(x, dict) or x.get("draft") or x.get("prerelease"):
            continue
        tag = x.get("tag_name")
        if not isinstance(tag, str) or not vkey(tag):
            continue
        ver = VER_RE.match(tag).group(1)
        if ver in seen:
            continue
        seen.add(ver)
        url = x.get("html_url")
        if not (isinstance(url, str) and url.startswith(PAGE + "/") and len(url) < 200 and re.fullmatch(r"[\w./:-]+", url)):
            url = f"{PAGE}/tag/v{ver}"
        pub = x.get("published_at")
        out.append({"version": ver, "published": pub[:10] if isinstance(pub, str) and re.match(r"\d{4}-\d\d-\d\d", pub) else "",
                    "url": url, "notes": _clean_text(x.get("body"))})
    return sorted(out, key=lambda r: vkey(r["version"]), reverse=True)[:10]


def github_releases():
    r = _get(LIST, LIST_MAX)
    return {"error": r["error"]} if "error" in r else {"list": parse_releases(r["body"])}


def local_notes(version):
    """This version's section of the installed RELEASE_NOTES.md: {"title", "date", "notes"}, or {}."""
    for path in NOTES:
        try:
            with open(path, encoding="utf-8", errors="replace") as fh:
                text = fh.read(4 * 1024 * 1024)
        except OSError:
            continue
        m = re.search(r"^## v" + re.escape(version) + r"(?::\s*(.*?))?\s*$", text, re.M)
        if not m:
            return {}
        rest = text[m.end():]
        end = re.search(r"^(## v\d|---\s*$)", rest, re.M)
        head = (m.group(1) or "").strip()
        date = re.search(r"\((\d{4}-\d\d-\d\d)\)$", head)
        return {"title": head[:date.start()].strip() if date else head, "date": date.group(1) if date else "",
                "notes": _clean_text((rest[:end.start()] if end else rest).strip())}
    return {}


def github_latest():
    """{"version", "url", "published"} or {"error"}."""
    req = urllib.request.Request(API, headers={"Accept": "application/vnd.github+json", "User-Agent": "AdminPanel-update-check",
                                               "X-GitHub-Api-Version": "2022-11-28"})
    opener = urllib.request.build_opener(_NoRedirect, urllib.request.HTTPSHandler(context=ssl.create_default_context()))
    try:
        with opener.open(req, timeout=15) as r:              # nosec B310: a fixed https address
            body = r.read(MAX_BYTES + 1)
    except urllib.error.HTTPError as e:
        return {"error": "GitHub has no release yet" if e.code == 404 else f"GitHub answered {e.code}"}
    except (OSError, ValueError, ssl.SSLError):
        return {"error": "Could not reach GitHub (no internet from this server, or blocked)"}
    if len(body) > MAX_BYTES:
        return {"error": "GitHub's answer was too large"}
    try:
        d = json.loads(body)
    except ValueError:
        return {"error": "GitHub's answer was not readable"}
    tag = d.get("tag_name") if isinstance(d, dict) else None
    if not isinstance(tag, str) or not vkey(tag):
        return {"error": "The latest release has no version number like v6.51.0"}
    url = d.get("html_url")
    if not (isinstance(url, str) and url.startswith(PAGE + "/") and len(url) < 200 and re.fullmatch(r"[\w./:-]+", url)):
        url = PAGE
    pub = d.get("published_at")
    return {"version": VER_RE.match(tag).group(1), "url": url, "published": pub[:25] if isinstance(pub, str) else ""}


def check():
    """Ask apt and (if switched on) GitHub; remember the answer; announce a new version once."""
    with _lock:
        current = own_version()
        res = {"checked": int(time.time()), "current": current, "apt": apt_info(),
               "github": github_latest() if enabled() else {"off": True}}
        if enabled():
            res["releases"] = github_releases()
        state["last"] = res
    view = summary(res)
    if view["newer"] and state.get("announced") != view["latest"]:
        state["announced"] = view["latest"]
        try:
            import mobileevents
            mobileevents.emit("panel_update", "info", f"AdminPanel {view['latest']} is available",
                              f"This server has {current}. {view['how_short']}", "host", None, "updates", None)
        except Exception:
            pass
        audit("system", "-", "selfupdate_found", version=view["latest"], current=current, source=view["source"])
    return view


def summary(res=None):
    """What the pages show."""
    res = res or state.get("last") or {}
    current = own_version()
    cur = vkey(current)
    apt = res.get("apt") or {}
    gh = res.get("github") or {}
    best, source, url = None, "", PAGE
    for ver, src in ((apt.get("candidate"), "apt"), (gh.get("version"), "github")):
        k = vkey(ver)
        if k and cur and k > cur and (best is None or k > vkey(best)):
            best, source = ver, src
    if gh.get("version") and gh.get("url") and best == gh.get("version"):
        url = gh["url"]
    elif best:
        url = f"{PAGE}/tag/v{best}"
    if not best:
        how, short = "", ""
    elif _fedora() and apt.get("repository"):       # 7.8.0: the dnf repository is set up
        how = "sudo dnf upgrade --refresh adminpanel\nsudo adminpanel-selfcheck"
        short = "Update with sudo dnf upgrade --refresh adminpanel, or Upgrade all on the Software updates page."
    elif _fedora():
        rpm = f"adminpanel-{best}-1.noarch.rpm"
        how = (f"curl -fLO https://github.com/{REPO}/releases/download/v{best}/{rpm}\n"
               f"sudo dnf upgrade ./{rpm}\nsudo adminpanel-selfcheck")
        short = "Download the .rpm from the release page and install it with dnf."
    elif source == "apt" or apt.get("repository"):
        how = "sudo apt update && sudo apt upgrade\nsudo adminpanel-selfcheck"
        short = "Update with sudo apt update && sudo apt upgrade, or Upgrade all on the Software updates page."
    else:
        deb = f"adminpanel_{best}_all.deb"
        how = (f"curl -fLO https://github.com/{REPO}/releases/download/v{best}/{deb}\n"
               f"sudo apt install ./{deb}\nsudo adminpanel-selfcheck")
        short = "Download the .deb from the release page and install it with apt."
    return {"current": current, "latest": best or "", "newer": bool(best), "source": source, "url": url, "how": how,
            "how_short": short, "checked": res.get("checked"), "enabled": enabled(),
            "apt_repository": bool(apt.get("repository")), "apt_candidate": apt.get("candidate", ""),
            "github_version": gh.get("version", ""), "github_error": gh.get("error", ""), "github_off": bool(gh.get("off"))}


@router.get("")
def view(user: str = Depends(current_user)):
    return summary()


_last_manual = [0.0]


@router.post("/check")
def check_now(request: Request, user: str = Depends(current_user)):
    now = time.time()
    if now - _last_manual[0] < MIN_GAP:
        raise HTTPException(429, "Checked a moment ago. Try again in half a minute.")
    _last_manual[0] = now
    audit(user, request.client.host, "selfupdate_check")
    return check()


class Settings(BaseModel):
    enabled: bool


@router.put("/settings")
def settings(body: Settings, request: Request, user: str = Depends(current_user)):
    state["enabled"] = bool(body.enabled)
    audit(user, request.client.host, "selfupdate_settings", github=bool(body.enabled))
    return summary()


def release_view():
    """What is new since this server's version (GitHub, from the last check, and apt), and this version's own notes."""
    res = state.get("last") or {}
    current = own_version()
    cur = vkey(current)
    rel = res.get("releases") or {}
    newer = [r for r in (rel.get("list") or []) if isinstance(r, dict) and cur and vkey(r.get("version")) and vkey(r["version"]) > cur]
    cand = (res.get("apt") or {}).get("candidate", "")
    if cand and cur and vkey(cand) and vkey(cand) > cur and not any(r["version"] == cand for r in newer):
        newer.insert(0, {"version": cand, "published": "", "url": f"{PAGE}/tag/v{cand}", "notes": "", "source": "apt"})
    newer.sort(key=lambda r: vkey(r["version"]), reverse=True)
    return {"current": current, "this": local_notes(current), "newer": newer, "checked": res.get("checked"),
            "github_off": not enabled(), "github_error": rel.get("error", "") if rel else "", "page": PAGE}


@router.get("/releases")
def releases(user: str = Depends(current_user)):
    return release_view()


@v1.get("/release-notes")
def phone_releases(request: Request, user: str = Depends(current_user)):
    """The same for the phone (6.60.0, contract section 31): at most 5 newer versions, each note up to 4000 characters."""
    require(request, user, "view")
    v = release_view()
    cut = lambda t: t if len(t) <= 4000 else t[:4000].rstrip() + "\n\n(The rest is on the release page.)"
    this = v["this"] or {}
    return reply(request, {
        "current": v["current"], "checked": v["checked"], "github_off": v["github_off"], "github_error": v["github_error"],
        "newer": [{"version": r["version"], "published": r.get("published", ""), "url": r.get("url", ""), "notes": cut(r.get("notes", "")),
                   "source": r.get("source", "github")} for r in v["newer"][:5]],
        "this": {"title": this.get("title", ""), "date": this.get("date", ""), "notes": cut(this.get("notes", ""))} if this else None})


@v1.get("/panel-update")
def phone_view(request: Request, user: str = Depends(current_user)):
    require(request, user, "view")
    s = summary()
    out = {k: s[k] for k in ("current", "latest", "newer", "source", "url", "how", "checked")}
    try:
        import mobileselfupdate                  # 6.62.0: host, can_update, needs_approval, run
        out.update(mobileselfupdate.run_info(request, user))
    except Exception:
        pass
    return reply(request, out)


def worker():
    time.sleep(FIRST)
    while True:
        try:
            check()
        except Exception:
            pass
        time.sleep(EVERY)


def start():
    threading.Thread(target=worker, name="selfupdate", daemon=True).start()
