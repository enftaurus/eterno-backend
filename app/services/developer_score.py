"""
Developer Score Service
=======================
Formula (stored here in the service layer, NOT in the database):

  score = github_commits * 0.5
        + github_stars   * 2.0
        + github_followers * 1.0
        + lc_easy_solved * 2
        + lc_medium_solved * 5
        + lc_hard_solved * 10
        + (lc_contest_rating or 0) * 0.05
        + (cf_rating or 0) * 0.04
        + login_streak * 3
        + total_active_days * 1

The result is written to user_stats.developer_score.
"""

from loguru import logger
from core.db_client import get_db
from repositories.github_repository import get_github_profile
from repositories.leetcode_repository import get_leetcode_profile
from repositories.codeforces_repository import get_codeforces_profile


def compute_developer_score(user_id: str) -> int:
    """
    Reads the latest platform data from DB and computes the developer score.
    Writes the result to user_stats.developer_score.
    Returns the computed score.
    """
    db = get_db()

    github = get_github_profile(user_id) or {}
    lc = get_leetcode_profile(user_id) or {}
    cf = get_codeforces_profile(user_id) or {}

    # Fetch user_stats for streak / active days
    stats_resp = db.table("user_stats").select("current_streak, total_active_days").eq("user_id", user_id).execute()
    stats = stats_resp.data[0] if stats_resp.data else {}

    score = 0.0

    # GitHub contributions
    score += (github.get("total_commits") or 0) * 0.5
    score += (github.get("total_stars") or 0) * 2.0
    score += (github.get("followers") or 0) * 1.0

    # LeetCode problems
    score += (lc.get("easy_solved") or 0) * 2
    score += (lc.get("medium_solved") or 0) * 5
    score += (lc.get("hard_solved") or 0) * 10
    score += (lc.get("contest_rating") or 0) * 0.05

    # Codeforces rating
    score += (cf.get("current_rating") or 0) * 0.04

    # Login engagement
    score += (stats.get("current_streak") or 0) * 3
    score += (stats.get("total_active_days") or 0) * 1

    final_score = int(score)

    # Persist to user_stats
    db.table("user_stats").update({"developer_score": final_score}).eq("user_id", user_id).execute()
    logger.info(f"[Score] Developer score for {user_id}: {final_score}")

    return final_score
