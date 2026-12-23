"""7.9.90: when the main disk would be full, at the rate it filled over the last week (the Free space pages, web and phone).

7.9.81 raises an alert when the disk would be full within 3 days. This says it calmly every day, before there is any alert:
"full in about 40 days at this rate", or "not filling up". The rate is a straight line through the readings of the last
7 days (the panel keeps one a minute, averaged into about 300 points), as alerts.fill_rate does for the alert, but
without its threshold: any steady rise counts. Fewer than 12 hours of readings: too early to tell. A rate that would
take more than a year is "not filling up"."""
import time
import psutil

WINDOW = 7 * 86400
MIN_SPAN = 12 * 3600
MAX_DAYS = 365


def trend(points):
    """(percent now, percentage points a second) by a straight line through [(t, percent)]; None with too few readings."""
    pts = [(t, d) for t, d in points if d is not None]
    if len(pts) < 6 or pts[-1][0] - pts[0][0] < MIN_SPAN:
        return None
    n = len(pts)
    mt, md = sum(t for t, _ in pts) / n, sum(d for _, d in pts) / n
    var = sum((t - mt) ** 2 for t, _ in pts)
    if var <= 0:
        return None
    return pts[-1][1], sum((t - mt) * (d - md) for t, d in pts) / var


def words(days):
    if days < 1.5:
        h = max(1, round(days * 24))
        return f"{h} hour{'s' if h != 1 else ''}"
    if days < 60:
        return f"{round(days)} days"
    return f"{round(days / 30.4)} months"


def forecast(now=None, series=None, total=None):
    """{percent, total, per_day, days_left, full_at, state, text, span, points: [[t, percent]]}. state: 'filling' (a date
    within a year), 'steady' (not filling up, or slower than a year), 'shrinking', 'early' (under 12 hours of readings)."""
    now = int(now or time.time())
    if series is None:
        import metrics
        _step, rows = metrics.series_between(now - WINDOW, now)
        series = [(p["t"], p["disk"]) for p in rows]
    total = total or psutil.disk_usage("/").total
    pts = [[int(t), round(d, 1)] for t, d in series if d is not None]
    tr = trend(pts)
    span = pts[-1][0] - pts[0][0] if pts else 0
    out = {"percent": pts[-1][1] if pts else None, "total": total, "per_day": None, "days_left": None, "full_at": None,
           "span": span, "points": pts}
    if tr is None:
        return {**out, "state": "early", "text": "Too early to tell: the panel needs 12 hours of readings to see a trend."}
    pct, slope = tr
    per_day = slope * 86400 / 100 * total                    # bytes a day
    out["per_day"] = int(per_day)
    days = (100 - pct) / (slope * 86400) if slope > 0 else None
    over = "the last week" if span >= 6 * 86400 else f"the last {words(span / 86400)}"
    if days is not None and days <= MAX_DAYS:
        full_at = now + int(days * 86400)
        return {**out, "state": "filling", "days_left": round(days, 1), "full_at": full_at,
                "text": f"At the rate of {over} (about {size(per_day)} a day), the disk would be full in about {words(days)}."}
    if slope < 0 and -per_day >= 50 * 1024 ** 2:
        return {**out, "state": "shrinking", "text": f"The disk is emptying: about {size(-per_day)} a day less over {over}."}
    return {**out, "state": "steady", "text": f"Not filling up: about the same as over {over}."}


def size(b):
    b = abs(b)
    return f"{b / 1024 ** 3:.1f} GB" if b >= 0.95 * 1024 ** 3 else f"{b / 1024 ** 2:.0f} MB"


_brief = {"t": 0, "v": None}


def brief(now=None):
    """7.9.91: {state, days_left, full_at} for the phone's summary (its Home disk gauge and home-screen widget), worked
    out at most every 10 minutes, since the summary is asked for every few seconds."""
    now = int(now or time.time())
    if _brief["v"] is None or now - _brief["t"] >= 600:
        f = forecast(now)
        _brief.update(t=now, v={"state": f["state"], "days_left": f["days_left"], "full_at": f["full_at"]})
    return dict(_brief["v"])
