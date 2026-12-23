"""Free-space overview for the phone: /api/mobile/v1/freespace (docs/mobile-api-v1.md, section 21).

It shapes what the root helper `adminpanel-freespace status` already reports (see freespace.py) into a short list of
things that could give space back, largest first. Removing packages and resizing volumes stay on the web panel (Storage, Free
up space). 7.9.81: the safe ones can be cleaned from the phone too (`cleanable` on an idea), by administrators on a full phone
(capability `freespace_clean`): POST /api/mobile/v1/freespace/clean {what}, what = apt_cache, kits or crash, with an
Idempotency-Key. They only delete caches and reports the system makes again or never needs.
  * every role may read it (`view`)
  * the answer holds sizes and at most eight package names, never paths or commands
  * the helper takes a few seconds (it asks apt), so the answer is kept for 30 seconds"""
import threading, time
from typing import Literal
from fastapi import Depends, HTTPException, Request
from pydantic import BaseModel
import freespace
from audit import audit
from auth import current_user
from mobileapi import router, reply, require, idempotent

KEEP_FOR = 30
CLEAN = {"apt_cache": ("apt-clean", "freespace_apt_clean", 180), "kits": ("kits-clean", "freespace_kits_clean", 180),
         "crash": ("crash-clean", "freespace_crash_clean", 120)}       # 7.9.81: the safe ones, by their idea id
MAX_NAMES = 8
_lock = threading.Lock()
_cache = {"t": 0.0, "data": None}


def _int(v):
    return int(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and v >= 0 else 0


def shape(d):
    """The helper's report as the phone sees it."""
    total, free = _int(d.get("total")), _int(d.get("free"))
    used = max(0, total - free)
    pk = [p for p in (d.get("removable") or []) if isinstance(p, dict) and isinstance(p.get("name"), str)]
    pk_bytes = sum(_int(p.get("bytes")) for p in pk)
    protected = any(bool(p.get("protected")) for p in pk)
    lv = d.get("lvm") if isinstance(d.get("lvm"), dict) else None
    can_grow = bool(lv and lv.get("can_grow"))
    grow = _int(lv.get("vg_free_bytes")) if lv else 0
    cache, journal = _int(d.get("apt_cache_bytes")), _int(d.get("journal_bytes"))
    names = [p["name"][:80] for p in sorted(pk, key=lambda p: -_int(p.get("bytes")))[:MAX_NAMES]]
    ideas = [
        {"id": "apt_cache", "title": "Package cache", "bytes": cache, "available": cache >= 1024 * 1024,
         "detail": "Downloaded installer files. Safe to empty; nothing installed is touched.", "where": "Storage, Free up space"},
        {"id": "unused_packages", "title": "Unused packages and old kernels", "bytes": pk_bytes, "available": bool(pk) and not protected,
         "detail": (f"{len(pk)} package{'s' if len(pk) != 1 else ''} nothing needs any more." if pk else "Nothing to remove.")
                   + (" The list holds a protected package, so the panel will refuse it." if protected else ""),
         "where": "Storage, Free up space", "examples": names},
        {"id": "journal", "title": "System journal", "bytes": journal, "available": journal >= 100 * 1024 * 1024,
         "detail": "Old system log entries. Trim them by size or age.", "where": "Logs, Log cleanup"},
        {"id": "kits", "title": "Unpacked update kits", "bytes": _int(d.get("kits_bytes")), "available": _int(d.get("kits_bytes")) >= 1024 * 1024,
         "detail": "AdminPanel's own update kits, unpacked when they were applied. Unpacked again whenever needed.", "where": "Storage, Free up space"},
        {"id": "crash", "title": "Crash reports", "bytes": _int(d.get("crash_bytes")), "available": _int(d.get("crash_count")) > 0,
         "detail": f"{_int(d.get('crash_count'))} report{'s' if _int(d.get('crash_count')) != 1 else ''} in /var/crash from programs that crashed.", "where": "Storage, Free up space"},
        {"id": "old_snaps", "title": "Old snap versions", "bytes": sum(_int(s.get("bytes")) for s in (d.get("old_snaps") or []) if isinstance(s, dict)),
         "available": bool(d.get("old_snaps")), "detail": "Previous versions snapd keeps of each snap. The ones in use stay.", "where": "Storage, Free up space"},
        {"id": "grow_root", "title": "Grow the root volume", "bytes": grow if can_grow else 0, "available": can_grow,
         "detail": "The volume group has unused space the main disk can grow into." if can_grow
                   else "No unused space in the volume group. Enlarge the virtual disk first." if lv else "The main disk is not on LVM.",
         "where": "Storage, Free up space"},
    ]
    for i in ideas:                      # 7.9.81: what the phone may clean itself
        i["cleanable"] = i["id"] in CLEAN and i["available"]
    ideas = [i for i in ideas if i["id"] not in ("kits", "old_snaps", "crash") or i["available"]]   # 7.9.81: only when there is something
    ideas.sort(key=lambda i: (-int(i["available"]), -i["bytes"]))
    return {"disk": {"total": total, "free": free, "used": used, "percent": round(used / total * 100, 1) if total else None},
            "ideas": ideas, "removable_error": str(d["removable_error"])[:200] if d.get("removable_error") else None}


@router.get("/freespace")
def overview(request: Request, user: str = Depends(current_user)):
    require(request, user, "view")
    now = time.time()
    with _lock:
        if _cache["data"] is None or now - _cache["t"] >= KEEP_FOR:
            _cache.update(data=shape(freespace.run("status", timeout=150)), t=now)      # raises HTTPException with a reason
        data = _cache["data"]
    return reply(request, data)


@router.get("/freespace/forecast")
def forecast(request: Request, user: str = Depends(current_user)):
    """7.9.90: when the main disk would be full at last week's rate (contract section 21)."""
    require(request, user, "view")
    import diskforecast
    return reply(request, diskforecast.forecast())


class Clean(BaseModel):
    what: Literal["apt_cache", "kits", "crash"]


@router.post("/freespace/clean")
def clean(body: Clean, request: Request, user: str = Depends(current_user)):
    """7.9.81: one of the safe clean-ups, from the phone (administrators on a full phone)."""
    require(request, user, "freespace_clean")
    name, event, timeout = CLEAN[body.what]
    ph = getattr(request.state, "phone", None) or {}

    def make():
        if not freespace._busy.acquire(blocking=False):
            raise HTTPException(409, "Another cleanup is running. Wait for it to finish.")
        try:
            res = freespace.run(name, timeout=timeout)
        except HTTPException as e:
            audit(user, request.client.host, event, ok=False, reason=str(e.detail)[:120], phone=ph.get("id", ""))
            raise
        finally:
            freespace._busy.release()
        audit(user, request.client.host, event, ok=True, freed=int(res.get("freed_bytes", 0) or 0), phone=ph.get("id", ""))
        with _lock:
            _cache["data"] = None                     # the next look reads the disk again
        return 200, {"result": str(res.get("result") or "")[:200], "freed_bytes": _int(res.get("freed_bytes")), "free": _int(res.get("free"))}
    return idempotent(request, user, "freespace_clean", body.model_dump(), make)
