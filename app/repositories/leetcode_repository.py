from datetime import datetime, timezone
from typing import Optional
from loguru import logger

from core.db_client import get_db
from models.leetcode import LeetCodeProfile, LeetCodeTopic


def upsert_leetcode_profile(user_id: str, profile: LeetCodeProfile) -> None:
    """Insert or update a user's LeetCode profile row."""
    db = get_db()
    now = datetime.now(timezone.utc).isoformat()
    row = {
        "user_id": user_id,
        "ranking": profile.ranking,
        "contest_rating": profile.contest_rating,
        "contest_attended": profile.contest_attended,
        "easy_solved": profile.easy_solved,
        "medium_solved": profile.medium_solved,
        "hard_solved": profile.hard_solved,
        "total_solved": profile.total_solved,
        "acceptance_rate": profile.acceptance_rate,
        "updated_at": now,
    }
    db.table("leetcode_profiles").upsert(row, on_conflict="user_id").execute()
    logger.debug(f"[LeetCode] Profile upserted for user {user_id}")


def replace_leetcode_topics(user_id: str, topics: list[LeetCodeTopic]) -> None:
    """Delete old topic rows and insert fresh ones (idempotent)."""
    db = get_db()
    db.table("leetcode_topics").delete().eq("user_id", user_id).execute()
    if not topics:
        return
    rows = [
        {"user_id": user_id, "topic": t.topic, "solved_count": t.solved_count}
        for t in topics
    ]
    db.table("leetcode_topics").insert(rows).execute()
    logger.debug(f"[LeetCode] {len(rows)} topics saved for user {user_id}")


def get_leetcode_profile(user_id: str) -> Optional[dict]:
    db = get_db()
    resp = db.table("leetcode_profiles").select("*").eq("user_id", user_id).execute()
    return resp.data[0] if resp.data else None


def get_leetcode_topics(user_id: str) -> list:
    db = get_db()
    resp = (
        db.table("leetcode_topics")
        .select("*")
        .eq("user_id", user_id)
        .order("solved_count", desc=True)
        .execute()
    )
    return resp.data or []
