"""The system journal on the phone (7.9.46; the web's Logs explorer, 7.9.44), on the v1 router. Read only.

GET /api/mobile/v1/journal?range=&priority=&ident=&q=&lines=     the newest entries that match, newest last, each
                                                                 {t (ms), p, u, m, c}; or start and end for a window
GET /api/mobile/v1/journal?after=<cursor>&...                    only entries newer than the cursor (live updates)
GET /api/mobile/v1/journal/volume?<the same filters>             how many match over time: buckets [t, errors,
                                                                 warnings, other]; partial when counting stopped early
GET /api/mobile/v1/journal/entry?cursor=                         one entry's fields (journal.FIELDS: never the
                                                                 command line or environment)
GET /api/mobile/v1/journal/sources                               the names entries come from (the Source filter)

Anyone who may view may read it, as on the web, where every signed-in user can open the Logs page. Ranges: 1h, 6h, 24h,
7d and boot (this boot); a window is a minute to as old as the journal goes.
"""
from typing import Optional
from fastapi import Depends, Query, Request
from auth import current_user
from mobileapi import router, reply, require
import journal

RANGE = r"^(1h|6h|24h|7d|boot)$"
LINES = (50, 500)


def _filters(priority, ident, q):
    return {"priority": priority, "ident": ident, "q": q}


@router.get("/journal")
def mobile_journal(request: Request, user: str = Depends(current_user), range: str = Query("24h", pattern=RANGE),
                   priority: int = -1, ident: str = "", q: str = "", lines: int = 200, after: str = "",
                   start: Optional[int] = None, end: Optional[int] = None):
    require(request, user, "view")
    n = max(LINES[0], min(lines, LINES[1]))
    d = journal.entries(lines=n, rng=range, unit="", after=after, start=start, end=end, user=user, **_filters(priority, ident, q))
    out = [{"t": e["t"], "p": e["p"], "u": str(e["u"])[:80], "m": str(e["m"])[:2000], "c": e["c"]} for e in d["entries"]]
    return reply(request, {"entries": out, "cursor": d["cursor"], "lines": n, "more": len(out) >= n and not after})


@router.get("/journal/volume")
def mobile_journal_volume(request: Request, user: str = Depends(current_user), range: str = Query("24h", pattern=RANGE),
                          priority: int = -1, ident: str = "", q: str = "", start: Optional[int] = None, end: Optional[int] = None):
    require(request, user, "view")
    v = journal.volume(rng=range, unit="", start=start, end=end, user=user, **_filters(priority, ident, q))
    return reply(request, {"from": v["start"], "to": v["end"], "step_seconds": v["step"], "total": v["total"], "partial": v["partial"],
                           "buckets": [[b["t"], b["err"], b["warn"], b["other"]] for b in v["buckets"]]})


@router.get("/journal/entry")
def mobile_journal_entry(request: Request, cursor: str, user: str = Depends(current_user)):
    require(request, user, "view")
    return reply(request, journal.entry(cursor, user=user))


@router.get("/journal/sources")
def mobile_journal_sources(request: Request, user: str = Depends(current_user)):
    require(request, user, "view")
    return reply(request, {"sources": journal.identifiers(user=user)})
