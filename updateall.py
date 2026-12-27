"""Update all on the app store's Installed tab (7.9.109): every app with an update, in one go, one at a time.

It is the automatic update's Update all (autoupdate.py, 6.88.0 and 7.9.33) with the newer fix versions of 7.9.107 added:
- a container with a newer build of its own tag (6.80.0's last check) is updated as the automatic update does it: the new one
  is watched for the Automatic updates wait, put back if it does not stay up, and then held;
- a stack with a newer image is updated as a stack;
- a container with no newer build but a newer fix version of its tag (1.29.3 -> 1.29.4) is changed to it, as Change version
  does it (watched for a minute, put back if it does not stay up);
- left out, with why: what the automatic update leaves out (not running, in the middle of its scheduled run, held), and an
  app whose only newer version is a minor or major one (it can change how the app works: Change version on its page).

It takes the automatic update's own lock, so it never runs beside the daily run or the phone's Update all (and they never
run beside it); its progress shows on the Containers page's automatic-update card and in the history there too. On the
Installed tab it is a job the page follows. Administrators only (/api/containers/templates is in roles.ADMIN_ONLY); on the
phone with the `templates` and `container_recreate` capabilities (contract section 59)."""
import contextlib, json, re, threading, time
from typing import List
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field
from auth import current_user
from audit import audit

router = APIRouter(prefix="/api/containers/templates")
KEY = r"^[cs]:[a-zA-Z0-9][a-zA-Z0-9_.-]{0,63}$"     # c:container or s:stack, as autoupdate's holds
MOST = 30
_now = {"job": ""}


def plan(user):
    """{running, error, apps: [{key, kind, how, id, name, title, icon, image, tag, why}], skipped: [{key, name, title, why}],
    checked}. how is build (a newer build of its tag), stack or version (tag is the version it changes to)."""
    import autoupdate, containers, imageupdates, storeinstalled
    inst = storeinstalled.installed(user)
    out = {"running": inst.get("running", False), "error": inst.get("error", ""), "apps": [], "skipped": [], "checked": None}
    if not out["running"]:
        return out
    res = imageupdates.results()
    out["checked"] = res.get("checked")
    listing = containers.listing(user).get("containers", [])
    todo, skipped = autoupdate.plan(autoupdate.everything(res, listing), res, listing, autoupdate.state())
    apps = {a["name"]: a for a in inst["apps"]}
    stacks = {}
    for a in inst["apps"]:
        if a["stack"]:
            stacks.setdefault(a["stack"], a)
    taken = set()

    def about(name, kind):
        a = apps.get(name) if kind == "c" else stacks.get(name)
        if kind == "s":
            return {"id": "", "title": "Stack " + name, "icon": (a or {}).get("icon"), "image": ""}
        return {"id": (a or {}).get("id", ""), "title": (a or {}).get("title", name), "icon": (a or {}).get("icon"), "image": (a or {}).get("image", "")}

    def tag_of(image):
        return image.rsplit(":", 1)[1] if ":" in image.rsplit("/", 1)[-1] else "latest"

    for kind, name, cid, remotes in todo:
        k = ("c:" if kind == "container" else "s:") + name
        taken.add(k)
        info = about(name, k[0])
        if kind == "container":
            out["apps"].append({"key": k, "kind": "container", "how": "build", "name": name, **info, "id": cid, "tag": tag_of(info["image"]),
                                "why": f"A newer build of {tag_of(info['image'])}"})
        else:
            n = len(remotes)
            out["apps"].append({"key": k, "kind": "stack", "how": "stack", "name": name, **info, "tag": "",
                                "why": "A newer image for " + ("1 of its containers" if n == 1 else f"{n} of its containers")})
    for name, why in skipped:
        k = ("s:" if name in stacks and name not in apps else "c:") + name
        taken.add(k)
        out["skipped"].append({"key": k, "name": name, "title": about(name, k[0])["title"], "why": why[0].upper() + why[1:] + "."})
    for a in inst["apps"]:                           # newer versions (7.9.107), for what has no newer build
        newer = a.get("newer") or {}
        k = "c:" + a["name"]
        if not any(newer.values()) or k in taken or (a["stack"] and "s:" + a["stack"] in taken):
            continue
        base = {"key": k, "name": a["name"], "title": a["title"]}
        if a["stack"]:
            big = (newer.get("fix") or newer.get("minor") or newer.get("major"))["tag"]
            out["skipped"].append({**base, "why": f"Version {big} is out: change it in the stack {a['stack']}'s file, on the Stacks page."})
        elif newer.get("fix"):
            out["apps"].append({**base, "kind": "container", "how": "version", "id": a["id"], "icon": a.get("icon"), "image": a["image"],
                                "tag": newer["fix"]["tag"], "why": f"Fix version {newer['fix']['tag']} (now {tag_of(a['image'])})"})
        else:
            big = (newer.get("minor") or newer.get("major"))["tag"]
            out["skipped"].append({**base, "why": f"Version {big} is a bigger change: use Change version on its page, after reading its notes."})
    out["apps"] = out["apps"][:MOST]
    return out


def running():
    import containers
    j = containers.JOBS.get(_now["job"]) if _now["job"] else None
    return j if j and j["status"] == "running" else None


def _version(s, who, ip):
    """One Change version, as on the container's page; returns (ok, why)."""
    import containers
    child = containers._new_job("recreate", f"Change {s['name']} to {s['tag']}", who)
    try:
        containers._recreate_worker(child, s["id"], s["name"], ip, "version", s["tag"])
    except Exception as e:                           # one app never stops the others
        containers._finish(child, False, str(e)[:300])
    return child["status"] == "done", child["error"]


def _worker(j, steps, skipped, ip):
    import autoupdate, containers, updatemaint
    who, ok_n = j["by"], 0
    done = []
    try:
        cfg, st = autoupdate.settings(), autoupdate.state()
        res = __import__("imageupdates").results().get("containers") or {}
        minutes = min(240, 10 + len(steps) * (int(cfg["wait"]) + 180) // 60)
        with (updatemaint.Holding("manual", minutes) if steps else contextlib.nullcontext()):
            for i, s in enumerate(steps, 1):
                j["current"] = {"step": i, "of": len(steps), "name": s["name"]}
                containers._feed(j, f"{i} of {len(steps)}: {s['title']} ({s['name']}), {s['why'][0].lower() + s['why'][1:]}...")
                if s["how"] == "version":
                    with autoupdate._lock:
                        autoupdate._progress["current"] = f"container {s['name']}"
                    ok, why = _version(s, who, ip)
                    r = {"t": int(time.time()), "kind": "container", "name": s["name"], "ok": ok, "rolled_back": False,
                         "why": "" if ok else why[:300], "tag": s["tag"]}
                    done.append(r)
                    with autoupdate._lock:
                        autoupdate._progress["done"].append(r)
                else:
                    if s["how"] == "build":
                        todo = [("container", s["name"], s["id"], [(res.get(s["name"]) or {}).get("remote", "")])]
                    else:
                        todo = [("stack", s["name"], "", sorted(v.get("remote", "") for v in res.values()
                                                                if v.get("project") == s["name"] and v.get("status") in ("update", "downloaded")))]
                    autoupdate._update_each(todo, cfg, who, ip, True, st, done)
                    r = done[-1]
                ok_n += r["ok"]
                j["steps"].append({"key": s["key"], "name": s["name"], "title": s["title"], "how": s["how"], "tag": s.get("tag", ""),
                                   "ok": r["ok"], "rolled_back": r["rolled_back"], "error": "" if r["ok"] else r["why"]})
                containers._feed(j, f"   {s['name']}: " + ("updated." if r["ok"] else ("put back as it was: " if r["rolled_back"] else "not updated: ") + r["why"]))
        for name, why in skipped:
            done.append({"t": int(time.time()), "kind": "skip", "name": name, "ok": True, "rolled_back": False, "why": why})
        st2 = {**autoupdate.state(), "held": st["held"]}       # the history and holds of this run, as the daily run keeps them
        st2["history"] = (done + st2["history"])[:autoupdate.KEEP]
        autoupdate._save_state(st2)
    except Exception as e:                           # never leave the lock held
        containers._feed(j, "Update all stopped: " + str(e)[:200])
    finally:
        with autoupdate._lock:
            autoupdate._run["on"] = False
            autoupdate._progress.update(on=False, current="", ended=int(time.time()))
        j.pop("current", None)
        bad = len(steps) - ok_n
        containers._finish(j, bad == 0, "" if not bad else f"{bad} of {len(steps)} could not be updated (each was left as it was).",
                           {"done": ok_n, "failed": bad, "steps": j["steps"]})
        audit(who, ip, "containers_update_all_done", updated=ok_n, failed=bad)


def start(keys, user, ip):
    """Starts Update all for these keys (only those the plan says to update now); returns its job."""
    import autoupdate, containers
    p = plan(user)
    if not p["running"]:
        raise HTTPException(400, p["error"] or "Docker is not running.")
    want = set(keys)
    steps = [a for a in p["apps"] if a["key"] in want]
    if not steps:
        raise HTTPException(409, "None of these apps has an update now. Look again.")
    with autoupdate._lock:
        if autoupdate._run["on"]:
            raise HTTPException(409, "An update is running already (Update all, or the automatic update). Wait for it to finish.")
        autoupdate._run["on"] = True
        autoupdate._progress.clear()
        autoupdate._progress.update(on=True, all=True, by=user, started=int(time.time()), ended=0, total=len(steps), current="",
                                    done=[], skipped=[{"name": s["name"], "why": s["why"]} for s in p["skipped"]])
    try:
        j = containers._new_job("update-all", f"Update {len(steps)} app" + ("" if len(steps) == 1 else "s"), user)
        j["steps"] = []
        _now["job"] = j["id"]
        audit(user, ip, "containers_update_all", count=len(steps), apps=",".join(s["name"] for s in steps)[:300])
        threading.Thread(target=_worker, args=(j, steps, [(s["name"], s["why"]) for s in p["skipped"]], ip), daemon=True).start()
    except Exception:
        with autoupdate._lock:
            autoupdate._run["on"] = False
        raise
    return j


def view(j):
    """The job as both pages show it."""
    return {"id": j["id"], "title": j["title"], "status": j["status"], "lines": list(j["lines"])[-40:], "error": j["error"],
            "started": j["started"], "ended": j["ended"], "current": j.get("current"), "steps": json.loads(json.dumps(j.get("steps", [])))}


class UpdateAll(BaseModel):
    model_config = ConfigDict(extra="forbid")
    keys: List[str] = Field(min_length=1, max_length=MOST)


def _keys(keys):
    if any(not re.fullmatch(KEY, x) for x in keys):
        raise HTTPException(400, "Not an app of this server")
    return keys


@router.get("/update-all")
def get_plan(user: str = Depends(current_user)):
    p = plan(user)
    r = running()
    p["job"] = r["id"] if r else ""
    return p


@router.post("/update-all")
def post(body: UpdateAll, request: Request, user: str = Depends(current_user)):
    j = start(_keys(body.keys), user, request.client.host)
    return {"job": j["id"]}


@router.get("/update-all/{jid}")
def job(jid: str, user: str = Depends(current_user)):
    import containers
    j = containers.JOBS.get(jid) if len(jid) <= 32 else None
    if not j or j.get("kind") != "update-all":
        raise HTTPException(404, "No such Update all (the panel may have restarted)")
    return view(j)
