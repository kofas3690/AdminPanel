"""The "Set up this server" checklist on the phone (7.9.66; on the web 7.9.65), on the v1 router.

GET /api/mobile/v1/setup, for anyone who may view: {items: [{id, title, done, detail, optional, screen, web}], done, total}.
done is true, false, or null when it could not be checked. screen is the app's own screen for it (backups, updates,
hangguard, uptime, vpn), or null when it is done on the web panel only; web is that page's path. The phone item is
done when asked from a phone. features.setup."""
from fastapi import Depends, Request
from auth import current_user
from mobileapi import router, reply, require
import firstrun

SCREENS = {"backups": "backups", "updates": "updates", "hangguard": "hangguard", "uptime": "uptime", "vpn": "vpn"}


def phone_view(d, on_phone):
    items = []
    for i in d["items"]:
        it = {"id": i["id"], "title": i["title"], "done": i["done"], "detail": i["detail"], "optional": i["optional"],
              "screen": SCREENS.get(i["id"]), "web": i["link"]}
        if i["id"] == "phone" and on_phone:
            it.update(done=True, detail="This phone is paired.")
        items.append(it)
    need = [i for i in items if not i["optional"]]
    return {"items": items, "done": sum(1 for i in need if i["done"]), "total": len(need)}


@router.get("/setup")
def mobile_setup(request: Request, fresh: bool = False, user: str = Depends(current_user)):
    require(request, user, "view")
    if fresh:
        firstrun.forget()
    return reply(request, phone_view(firstrun.checklist(user), getattr(request.state, "phone", None) is not None))
