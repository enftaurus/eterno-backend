from datetime import datetime, timezone
from typing import Optional
from loguru import logger

from core.db_client import get_db


# ─────────────────────────────────────────
# Upsert a single activity event
# ─────────────────────────────────────────

def upsert_activity_event(
    user_id: str,
    platform: str,
    activity: str,
    activity_date: str,         # ISO date string "YYYY-MM-DD"
    activity_count: int,
    metadata: Optional[dict] = None,
) -> None:
    """
    Upsert an activity_events row keyed on (user_id, platform, activity_date, activity).
    If a row for the same day + platform + activity already exists it is updated in-place,
    so re-running sync never creates duplicate rows.
    """
    db = get_db()

    existing = (
        db.table("activity_events")
        .select("id")
        .eq("user_id", user_id)
        .eq("platform", platform)
        .eq("activity", activity)
        .eq("activity_date", activity_date)
        .execute()
    )

    row = {
        "user_id": user_id,
        "platform": platform,
        "activity": activity,
        "activity_date": activity_date,
        "activity_count": activity_count,
        "metadata": metadata or {},
    }

    if existing.data:
        db.table("activity_events").update(row).eq("id", existing.data[0]["id"]).execute()
    else:
        db.table("activity_events").insert(row).execute()


# ─────────────────────────────────────────
# Bulk upsert from a date → count dict
# ─────────────────────────────────────────

def bulk_upsert_activity(
    user_id: str,
    platform: str,
    activity: str,
    date_count_map: dict,       # {"YYYY-MM-DD": count}
    metadata_fn=None,           # optional callable(date, count) -> dict
) -> None:
    """Efficiently upsert many activity_events rows for a single platform."""
    for date_str, count in date_count_map.items():
        if count <= 0:
            continue
        meta = metadata_fn(date_str, count) if metadata_fn else {}
        upsert_activity_event(user_id, platform, activity, date_str, count, meta)
    logger.debug(f"[Activity] Bulk upserted {len(date_count_map)} events for {platform}/{user_id}")


# ─────────────────────────────────────────
# Query heatmap data (all platforms)
# ─────────────────────────────────────────

def get_heatmap_data(user_id: str, days: int = 365) -> dict:
    """
    Returns a dict keyed by date string, where each value is a dict of
    {platform: activity_count} for that day.

    Example:
        {
            "2026-07-15": {"github": 18, "leetcode": 9, "codeforces": 4},
            "2026-07-14": {"github": 5},
        }
    """
    from datetime import date, timedelta
    cutoff = (date.today() - timedelta(days=days)).isoformat()

    db = get_db()
    resp = (
        db.table("activity_events")
        .select("platform, activity_date, activity_count")
        .eq("user_id", user_id)
        .gte("activity_date", cutoff)
        .execute()
    )

    heatmap: dict = {}
    for row in (resp.data or []):
        d = row["activity_date"]
        p = row["platform"]
        c = row["activity_count"] or 0
        if d not in heatmap:
            heatmap[d] = {}
        heatmap[d][p] = heatmap[d].get(p, 0) + c

    return heatmap


# ─────────────────────────────────────────
# Recent activity feed
# ─────────────────────────────────────────

def get_recent_activity(user_id: str, limit: int = 20) -> list:
    """Return the N most recent activity_events rows for a user."""
    db = get_db()
    resp = (
        db.table("activity_events")
        .select("platform, activity, activity_date, activity_count, metadata")
        .eq("user_id", user_id)
        .order("activity_date", desc=True)
        .limit(limit)
        .execute()
    )
    return resp.data or []
