"""The app store's Installed tab (7.9.108): the apps running here, as the store shows them.

Each container is matched to the store by its image (without tag or registry, as apptemplates._image_repo compares
them): a panel template or a LinuxServer.io one gives its title, what it is and its category; an image from Docker Hub
its name; anything else (another registry, an image built here) is listed as it is. This works for containers started
before the Installed tab, from the store or not, since it needs no mark on the container.

With each: its state, the Open links of its published ports (as the phone's, mobilecontainers.open_links), an update of
its own tag (6.80.0, from the last check) and newer versions (7.9.107, only what is already known: the Installed tab
never asks Docker Hub itself). Containers of a stack are grouped under the stack. For administrators, as the store
(/api/containers/templates is in roles.ADMIN_ONLY); on the phone with the `templates` capability."""
from fastapi import APIRouter, Depends
from auth import current_user

router = APIRouter(prefix="/api/containers/templates")


def installed(user):
    import apptemplates, containers, containerversions
    d = containers.listing(user)
    if not d.get("installed") or not d.get("running"):
        return {"running": False, "error": str(d.get("error", ""))[:300], "apps": [], "counts": {}}
    try:
        import lsiocatalog
        more, _ = lsiocatalog.templates()
    except Exception:
        more = []
    by_repo = {}
    for t in apptemplates.CATALOG + apptemplates.STACKS + more:       # the panel's own first: it wins over LinuxServer.io's
        by_repo.setdefault(apptemplates._image_repo(t.get("image", "")), t)
    try:
        import mobilecontainers
        vpn = mobilecontainers._vpn()
        links = lambda c: mobilecontainers.open_links(c.get("ports", ""), c.get("image", ""), vpn) if c.get("state") == "running" else []
    except Exception:
        links = lambda c: []
    apps = []
    for c in d.get("containers", []):
        image = c.get("image", "")
        repo = apptemplates._image_repo(image)
        t = by_repo.get(repo)
        hub = containerversions.hub_repo(image)
        if t:
            source = "panel" if t.get("source", "panel") == "panel" else "lsio"
            title, about, category, tid = t.get("title", repo), t.get("about", ""), t.get("category", ""), t.get("id", "")
        elif hub:
            source, title, about, category, tid = "hub", hub[0][8:] if hub[0].startswith("library/") else hub[0], "", "", ""
        else:                                        # with its registry, so it is not taken for a Docker Hub name
            full = image.split("@", 1)[0]
            if ":" in full.rsplit("/", 1)[-1]:
                full = full.rsplit(":", 1)[0]
            source, title, about, category, tid = "other", full or c.get("name", ""), "", "", ""
        newer = containerversions.known(image)
        apps.append({"id": c["id"], "name": c.get("name", ""), "image": image, "state": c.get("state", ""), "status": c.get("status", ""),
                     "health": c.get("health", ""), "stack": c.get("project", "") or "", "icon": c.get("icon"),
                     "title": str(title)[:100], "about": str(about)[:300], "category": str(category)[:60], "template": tid, "source": source,
                     "update": c.get("update", "") or "", "newer": newer, "open": links(c)})
    apps.sort(key=lambda a: (a["stack"] != "", a["stack"], a["title"].lower(), a["name"].lower()))
    counts = {"apps": len(apps), "running": sum(1 for a in apps if a["state"] == "running"),
              "updates": sum(1 for a in apps if a["update"] == "update" or (a["newer"] and any(a["newer"].values())))}
    return {"running": True, "error": "", "apps": apps, "counts": counts}


@router.get("/installed")
def installed_route(user: str = Depends(current_user)):
    return installed(user)
