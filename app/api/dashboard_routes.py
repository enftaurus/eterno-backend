"""
Dashboard Routes
================
GET /dashboard  — Returns all aggregated data for the dashboard in a single request.
Server-side aggregation minimises frontend round-trips.
"""

from fastapi import APIRouter, Depends, HTTPException, status

from api.auth_routes import get_current_user_id
from core.db_client import get_db
from repositories.github_repository import get_github_profile, get_github_repositories, get_github_languages
from repositories.leetcode_repository import get_leetcode_profile, get_leetcode_topics
from repositories.codeforces_repository import get_codeforces_profile
from services.activity_service import get_heatmap_data, get_recent_activity

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("", status_code=status.HTTP_200_OK)
async def get_dashboard(user_id: str = Depends(get_current_user_id)):
    """
    Aggregated dashboard payload. All platform data + heatmap + recent activity
    in one request. Failed platform data is returned as null (never blocks).
    """
    db = get_db()

    # ── user_stats ────────────────────────────────────────────────
    stats_resp = (
        db.table("user_stats")
        .select("*")
        .eq("user_id", user_id)
        .execute()
    )
    stats = stats_resp.data[0] if stats_resp.data else {}

    # ── platform_accounts (last synced timestamps) ────────────────
    pa_resp = (
        db.table("platform_accounts")
        .select("platform, username, is_verified, last_synced_at")
        .eq("user_id", user_id)
        .execute()
    )
    platform_accounts = {row["platform"]: row for row in (pa_resp.data or [])}

    # ── Platform-specific data (graceful null on failure) ─────────
    def safe(fn, *args):
        try:
            return fn(*args)
        except Exception:
            return None

    async def safe_async(fn, *args):
        try:
            return await fn(*args)
        except Exception:
            return None

    github_profile = safe(get_github_profile, user_id)
    github_repos = (await safe_async(get_github_repositories, user_id)) or []
    github_langs = safe(get_github_languages, user_id) or []
    lc_profile = safe(get_leetcode_profile, user_id)
    lc_topics = safe(get_leetcode_topics, user_id) or []
    cf_profile = safe(get_codeforces_profile, user_id)

    # ── Heatmap (last 365 days) ───────────────────────────────────
    heatmap = safe(get_heatmap_data, user_id, 365) or {}

    # ── Recent activity feed ──────────────────────────────────────
    recent = safe(get_recent_activity, user_id, 20) or []

    # ── Welcome-back payload ──────────────────────────────────────
    welcome_back = {
        "full_name": None,
        "current_streak": stats.get("current_streak", 0),
        "longest_streak": stats.get("longest_streak", 0),
        "last_login": stats.get("last_login"),
        "developer_score": stats.get("developer_score", 0),
        "total_logins": stats.get("total_logins", 0),
        "is_first_login": (stats.get("total_logins") or 0) <= 1,
    }

    # Fetch user full_name for welcome popup
    user_resp = db.table("users").select("full_name").eq("id", user_id).execute()
    if user_resp.data:
        welcome_back["full_name"] = user_resp.data[0]["full_name"]

    return {
        "user_stats": {
            "developer_score": stats.get("developer_score", 0),
            "current_streak": stats.get("current_streak", 0),
            "longest_streak": stats.get("longest_streak", 0),
            "total_logins": stats.get("total_logins", 0),
            "total_active_days": stats.get("total_active_days", 0),
            "last_login": stats.get("last_login"),
            "last_activity_date": stats.get("last_activity_date"),
        },
        "platform_accounts": {
            p: {
                "username": v.get("username"),
                "is_verified": v.get("is_verified"),
                "last_synced_at": v.get("last_synced_at"),
            }
            for p, v in platform_accounts.items()
        },
        "github": {
            "profile": github_profile,
            "repositories": github_repos,
            "languages": github_langs,
        },
        "leetcode": {
            "profile": lc_profile,
            "topics": lc_topics,
        },
        "codeforces": {
            "profile": cf_profile,
        },
        "activity_heatmap": heatmap,
        "recent_activity": recent,
        "welcome_back": welcome_back,
    }
