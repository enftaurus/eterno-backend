"""
Login Service
=============
Records a user login session and updates:
  - user_sessions  (IP, UA, browser, device, OS)
  - user_stats     (total_logins, last_login, last_activity_date, total_active_days,
                    current_streak, longest_streak)
"""

from datetime import datetime, date, timezone
from typing import Optional

from loguru import logger
from user_agents import parse as parse_ua

from core.db_client import get_db


def record_login(
    user_id: str,
    ip_address: Optional[str] = None,
    user_agent_string: Optional[str] = None,
) -> dict:
    """
    Call this on every successful login.
    Returns the updated user_stats dict (useful for the welcome-back popup).
    """
    db = get_db()
    now = datetime.now(timezone.utc)
    today = date.today()

    # ── Parse user-agent ─────────────────────────────────────────
    browser = device = os_name = None
    if user_agent_string:
        ua = parse_ua(user_agent_string)
        browser = ua.browser.family
        device = "Mobile" if ua.is_mobile else ("Tablet" if ua.is_tablet else "Desktop")
        os_name = ua.os.family

    # ── Insert into user_sessions ─────────────────────────────────
    db.table("user_sessions").insert({
        "user_id": user_id,
        "login_at": now.isoformat(),
        "ip_address": ip_address,
        "user_agent": user_agent_string,
        "browser": browser,
        "device": device,
        "operating_system": os_name,
    }).execute()

    # ── Fetch current user_stats ─────────────────────────────────
    stats_resp = (
        db.table("user_stats")
        .select("*")
        .eq("user_id", user_id)
        .execute()
    )
    stats = stats_resp.data[0] if stats_resp.data else {}

    last_activity_date = stats.get("last_activity_date")  # could be a date str or None
    current_streak: int = stats.get("current_streak") or 0
    longest_streak: int = stats.get("longest_streak") or 0
    total_logins: int = stats.get("total_logins") or 0
    total_active_days: int = stats.get("total_active_days") or 0

    # ── Compute streak logic ─────────────────────────────────────
    if last_activity_date:
        if isinstance(last_activity_date, str):
            last_date = date.fromisoformat(last_activity_date[:10])
        else:
            last_date = last_activity_date

        delta = (today - last_date).days

        if delta == 0:
            # Same day login — streak unchanged
            pass
        elif delta == 1:
            # Consecutive day — extend streak
            current_streak += 1
        else:
            # Gap — reset streak
            current_streak = 1

        if delta > 0:
            # New calendar day — count as active day
            total_active_days += 1
    else:
        # First ever login
        current_streak = 1
        total_active_days = 1

    if current_streak > longest_streak:
        longest_streak = current_streak

    # ── Persist updated stats ─────────────────────────────────────
    update_payload = {
        "total_logins": total_logins + 1,
        "last_login": now.isoformat(),
        "last_activity_date": today.isoformat(),
        "total_active_days": total_active_days,
        "current_streak": current_streak,
        "longest_streak": longest_streak,
        "updated_at": now.isoformat(),
    }
    db.table("user_stats").update(update_payload).eq("user_id", user_id).execute()

    logger.info(
        f"[Login] user={user_id} streak={current_streak} "
        f"logins={total_logins + 1} active_days={total_active_days}"
    )

    return {
        **stats,
        **update_payload,
        "current_streak": current_streak,
        "longest_streak": longest_streak,
    }


def record_logout(user_id: str) -> None:
    """
    Finds the user's active session (most recent session where logout_at is null)
    and sets logout_at to the current time.
    """
    db = get_db()
    now = datetime.now(timezone.utc)
    # Find the most recent active session
    resp = (
        db.table("user_sessions")
        .select("id")
        .eq("user_id", user_id)
        .is_("logout_at", "null")
        .order("login_at", desc=True)
        .limit(1)
        .execute()
    )
    if resp.data:
        session_id = resp.data[0]["id"]
        db.table("user_sessions").update({
            "logout_at": now.isoformat()
        }).eq("id", session_id).execute()
        logger.info(f"[Logout] Recorded logout for user {user_id} session {session_id}")
