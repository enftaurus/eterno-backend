from datetime import datetime, timezone
from typing import Optional
from loguru import logger

from core.db_client import get_db
from models.codeforces import CodeforcesProfile


def upsert_codeforces_profile(user_id: str, profile: CodeforcesProfile) -> None:
    """Insert or update a user's Codeforces profile row."""
    db = get_db()
    now = datetime.now(timezone.utc).isoformat()
    row = {
        "user_id": user_id,
        "current_rating": profile.current_rating,
        "max_rating": profile.max_rating,
        "current_rank": profile.current_rank,
        "max_rank": profile.max_rank,
        "contests_attended": profile.contests_attended,
        "contribution": profile.contribution,
        "friend_of_count": profile.friend_of_count,
        "updated_at": now,
    }
    db.table("codeforces_profiles").upsert(row, on_conflict="user_id").execute()
    logger.debug(f"[Codeforces] Profile upserted for user {user_id}")


def get_codeforces_profile(user_id: str) -> Optional[dict]:
    db = get_db()
    resp = db.table("codeforces_profiles").select("*").eq("user_id", user_id).execute()
    return resp.data[0] if resp.data else None
