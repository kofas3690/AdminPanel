"""Newer versions of a container's image (7.9.107).

Since 6.80.0 the panel says when a container's own tag (nginx:1.29.3, or latest) has a newer build. This adds what that
cannot see: newer *versions*. A container on nginx:1.29.3 is told that 1.29.4 (a fix), 1.30.0 (a newer minor version)
or 2.0.1 (a new major version) is out, and an administrator can move it there: Change version recreates it on that
tag with the same settings, watches it for a minute and puts the old one back if it does not stay up (the Docker
helper's `version ID BY TAG`).

Only images whose tags Docker Hub lists: Docker Hub's own (nginx, grafana/grafana...) and LinuxServer.io's
(lscr.io/linuxserver/x is linuxserver/x on Docker Hub). A tag is a version when it reads like one: 1, 1.29, 1.29.3,
v2.1.0, with an optional ending (-alpine, -bookworm). Newer versions keep the same shape and ending, so 1.29.3-alpine
only moves to -alpine tags and a release candidate (-rc1) is never offered for a plain version. LinuxServer.io's build
numbers (-ls123) count after the version. Only tags built for this server's processor count. A Compose container is
updated with its stack, so it is listed with no button. Read from Docker Hub without an account, at most once in six
hours per image (Check now asks again)."""
import re, threading, time
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from auth import current_user

router = APIRouter(prefix="/api/containers")
KEEP_FOR = 6 * 3600
PAGES = 3                                            # up to 300 tags, newest first
VER = re.compile(r"^(v?)(\d{1,9}(?:\.\d{1,9}){0,3})(-[A-Za-z0-9._-]{1,100})?$")
LS = re.compile(r"^(.*?)-?ls(\d{1,6})$")
TAG = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}$")
_tags = {}                                           # repo -> (when, [(tag, here, updated)])
_lock = threading.Lock()


def version(tag):
    """'1.29.3-alpine' -> (('', 3, '-alpine'), (1, 29, 3, 0)): its track (prefix, how many numbers, ending) and its numbers
    (with a LinuxServer.io build number last); None when the tag is not a version (latest, stable, a date-less name)."""
    m = VER.fullmatch(tag or "")
    if not m:
        return None
    nums = tuple(int(x) for x in m[2].split("."))
    end, build = m[3] or "", 0
    lm = LS.fullmatch(end)
    if lm:
        end, build = lm[1], int(lm[2])
    return (m[1], len(nums), end), nums + (build,)


def kind(cur, new):
    """fix (the same major and minor), minor (the same major) or major, from two version number tuples."""
    a, b = cur[:-1], new[:-1]
    if len(a) >= 3 and a[:2] == b[:2]:
        return "fix"
    if len(a) >= 2 and a[:1] == b[:1]:
        return "minor"
    return "major"


def newer(tag, tags):
    """The newest of each kind newer than tag, among [(name, here, updated)]: {fix, minor, major} -> {tag, updated} or None."""
    v = version(tag)
    out = {"fix": None, "minor": None, "major": None}
    if not v:
        return out
    track, cur = v
    best = {}
    for name, here, updated in tags:
        w = version(name)
        if not here or not w or w[0] != track or w[1] <= cur:
            continue
        k = kind(cur, w[1])
        if k not in best or w[1] > best[k][0]:
            best[k] = (w[1], name, updated)
    for k, (_, name, updated) in best.items():
        out[k] = {"tag": name, "updated": updated}
    return out


def hub_repo(image):
    """The Docker Hub repository whose tags this image has, or None (another registry, a pinned build, no tag)."""
    import imageupdates
    p = imageupdates.parse_ref(image)
    if not p or p[3]:
        return None
    reg, repo, tag = p[0], p[1], p[2]
    if reg == "registry-1.docker.io":
        return repo, tag
    if reg == "lscr.io" and repo.startswith("linuxserver/"):
        return repo, tag
    return None


def tags_of(repo, refresh=False):
    """[(tag, here, updated)] of a Docker Hub repository, newest first, kept six hours."""
    now = time.time()
    with _lock:
        hit = _tags.get(repo)
    if hit and not refresh and now - hit[0] < KEEP_FOR:
        return hit[1]
    import dockerhub
    me, out = dockerhub.here_arch(), []
    for page in range(1, PAGES + 1):
        d = dockerhub.fetch(f"/v2/repositories/{repo}/tags?page={page}&page_size=100&ordering=last_updated")
        for t in (d.get("results") or []) if isinstance(d, dict) else []:
            if not isinstance(t, dict) or not TAG.fullmatch(str(t.get("name", ""))):
                continue
            archs = [str(i.get("architecture", "")) for i in (t.get("images") or []) if isinstance(i, dict) and i.get("os", "linux") == "linux"]
            out.append((t["name"], not archs or me in archs, str(t.get("last_updated") or "")[:40]))
        if not (isinstance(d, dict) and d.get("next")):
            break
    with _lock:
        if len(_tags) > 500:
            _tags.clear()
        _tags[repo] = (now, out)
    return out


def known(image):
    """7.9.108: the newer versions of an image from what was already read (never asks Docker Hub): {fix, minor, major}, or
    None when its tags were not read in the last six hours or it has no version tag."""
    hr = hub_repo(image)
    if not hr or not version(hr[1]):
        return None
    with _lock:
        hit = _tags.get(hr[0])
    if not hit or time.time() - hit[0] >= KEEP_FOR:
        return None
    return newer(hr[1], hit[1])


def forget():
    with _lock:
        _tags.clear()


def check(user, refresh=False):
    """Every container whose image has newer versions, or that was looked at: {containers, checked, failed}."""
    import containers, dockerhub
    from concurrent.futures import ThreadPoolExecutor
    rows = containers.listing(user).get("containers", [])
    wanted = {}
    for c in rows:
        hr = hub_repo(c.get("image", ""))
        if hr and version(hr[1]):
            wanted.setdefault(hr[0], []).append((c, hr[1]))

    def one(repo):
        try:
            return repo, tags_of(repo, refresh)
        except HTTPException:
            return repo, None
    with ThreadPoolExecutor(max_workers=4) as ex:
        got = dict(ex.map(one, list(wanted)))
    out, failed = [], 0
    for repo, items in wanted.items():
        tags = got.get(repo)
        if tags is None:
            failed += 1
            continue
        for c, tag in items:
            n = newer(tag, tags)
            out.append({"id": c["id"], "name": c["name"], "image": c.get("image", ""), "repo": repo, "tag": tag,
                        "stack": c.get("project") or "", "fix": n["fix"], "minor": n["minor"], "major": n["major"],
                        "newer": any(n.values())})
    out.sort(key=lambda x: (not x["newer"], x["name"].lower()))
    return {"containers": out, "checked": int(time.time()), "failed": failed, "arch": dockerhub.here_arch()}


def _admin(user):
    import security
    if not security.is_admin(user):
        raise HTTPException(403, "Only administrators can look for newer versions")


@router.get("/versions")
def versions(refresh: bool = False, user: str = Depends(current_user)):
    _admin(user)
    return check(user, refresh)


class VersionAsk(BaseModel):
    id: str = Field(pattern=r"^[0-9a-f]{12,64}$")
    tag: str = Field(pattern=r"^[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}$")


def start(cid, tag, user, ip):
    """Change one container to another tag of its image, as a job; checks it is a container here, not of a stack, and a
    version newer or older on the same track. Returns (job, name)."""
    import containers
    row = next((c for c in containers.listing(user).get("containers", []) if c["id"] == cid), None)
    if not row:
        raise HTTPException(404, "Docker has no such container")
    if row.get("project"):
        raise HTTPException(409, f"{row['name']} belongs to the stack {row['project']}: change its version in the stack's file (Stacks).")
    hr = hub_repo(row.get("image", ""))
    if not hr or not version(hr[1]):
        raise HTTPException(409, f"{row['name']}'s image has no version this panel can change.")
    a, b = version(hr[1]), version(tag)
    if not b or a[0] != b[0] or a[1] == b[1]:
        raise HTTPException(400, f"{tag} is not another version of {hr[1]} (the same shape and ending).")
    j = containers._new_job("recreate", f"Change {row['name']} to {tag}", user)
    threading.Thread(target=containers._recreate_worker, args=(j, cid, row["name"], ip, "version", tag), daemon=True).start()
    return j, row["name"]


@router.post("/version")
def change(body: VersionAsk, request: Request, user: str = Depends(current_user)):
    _admin(user)
    j, _ = start(body.id, body.tag, user, request.client.host)
    return {"job": j["id"]}
