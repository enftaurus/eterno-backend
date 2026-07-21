"""
LeetCode Sync Service
=====================
Uses httpx.AsyncClient with the official LeetCode GraphQL endpoint.
No unofficial APIs.

Fetches:
  - User profile stats (ranking, contest rating, solved counts, acceptance rate)
  - Problems solved by topic tag
  - Yearly submission calendar (daily submission counts)

Writes to:
  - leetcode_profiles
  - leetcode_topics
  - activity_events (platform=leetcode, activity=submission)
"""

import asyncio
from datetime import datetime, timezone, date
from typing import Optional

import httpx
from loguru import logger

from core.db_client import get_db
from models.leetcode import LeetCodeProfile, LeetCodeTopic
from repositories.leetcode_repository import upsert_leetcode_profile, replace_leetcode_topics
from services.activity_service import upsert_activity_event

LEETCODE_GQL = "https://leetcode.com/graphql"
TIMEOUT = 30.0

_HEADERS = {
    "Content-Type": "application/json",
    "Referer": "https://leetcode.com",
    "User-Agent": "Mozilla/5.0 (compatible; Eterno/2.0)",
}


async def _gql(client: httpx.AsyncClient, query: str, variables: dict = None) -> dict:
    """Execute LeetCode GraphQL via curl subprocess to bypass Cloudflare TLS 499 blocks, with httpx fallback."""
    import json
    payload = json.dumps({"query": query, "variables": variables or {}})
    cmd = [
        "curl",
        "-s",
        "https://leetcode.com/graphql",
        "-H",
        "content-type: application/json",
        "-H",
        "user-agent: Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36",
        "-H",
        "referer: https://leetcode.com",
        "--data-raw",
        payload,
    ]
    try:
        proc = await asyncio.create_subprocess_exec(
            *cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
        )
        stdout, _ = await proc.communicate()
        if proc.returncode == 0 and stdout:
            res = json.loads(stdout.decode("utf-8"))
            if "data" in res or "errors" in res:
                return res
    except Exception as e:
        logger.warning(f"[LeetCode] Curl execution failed, trying httpx fallback: {e}")

    resp = await client.post(LEETCODE_GQL, json={"query": query, "variables": variables or {}}, headers=_HEADERS)
    resp.raise_for_status()
    return resp.json()


# ── GraphQL Queries ───────────────────────────────────────────────────────────

_PROFILE_QUERY = """
query userPublicProfile($username: String!) {
  matchedUser(username: $username) {
    submitStats: submitStatsGlobal {
      acSubmissionNum {
        difficulty
        count
        submissions
      }
    }
    profile {
      ranking
      reputation
    }
    userCalendar {
      submissionCalendar
    }
  }
  userContestRanking(username: $username) {
    rating
    attendedContestsCount
  }
}
"""

_TOPICS_QUERY = """
query skillStats($username: String!) {
  matchedUser(username: $username) {
    tagProblemCounts {
      advanced {
        tagName
        problemsSolved
      }
      intermediate {
        tagName
        problemsSolved
      }
      fundamental {
        tagName
        problemsSolved
      }
    }
  }
}
"""


async def sync_leetcode_user(user_id: str, lc_username: str) -> dict:
    """
    Full sync for one LeetCode user.
    Returns a summary dict. Raises on failure.
    """
    logger.info(f"[LeetCode] Syncing {lc_username} for user {user_id}")
    async with httpx.AsyncClient(timeout=TIMEOUT) as client:
        # ── 1. Profile + calendar ─────────────────────────────────
        data = await _gql(client, _PROFILE_QUERY, {"username": lc_username})
        matched = (data.get("data") or {}).get("matchedUser") or {}
        contest_data = (data.get("data") or {}).get("userContestRanking") or {}

        submit_stats = matched.get("submitStats", {}).get("acSubmissionNum", [])
        solved_map = {s["difficulty"]: s["count"] for s in submit_stats}

        total_solved = solved_map.get("All", 0)
        easy = solved_map.get("Easy", 0)
        medium = solved_map.get("Medium", 0)
        hard = solved_map.get("Hard", 0)

        # Acceptance rate derived from total submissions vs accepted
        all_submissions = next((s["submissions"] for s in submit_stats if s["difficulty"] == "All"), 0)
        acceptance_rate = round((total_solved / all_submissions * 100), 2) if all_submissions else 0.0

        profile_stats = matched.get("profile", {})
        ranking = profile_stats.get("ranking")

        contest_rating = contest_data.get("rating")
        contest_attended = contest_data.get("attendedContestsCount")

        profile = LeetCodeProfile(
            ranking=ranking,
            contest_rating=contest_rating,
            contest_attended=contest_attended,
            easy_solved=easy,
            medium_solved=medium,
            hard_solved=hard,
            total_solved=total_solved,
            acceptance_rate=acceptance_rate,
        )

        # ── 2. Submission calendar ────────────────────────────────
        calendar_raw = matched.get("userCalendar", {})
        submission_calendar_str = calendar_raw.get("submissionCalendar", "{}")
        import json as _json
        # Calendar is a JSON string: {"<unix_timestamp>": count, ...}
        try:
            ts_map: dict = _json.loads(submission_calendar_str)
        except Exception:
            ts_map = {}

        # Convert Unix timestamps → "YYYY-MM-DD"
        daily_submissions: dict = {}
        for ts_str, count in ts_map.items():
            try:
                day = datetime.utcfromtimestamp(int(ts_str)).strftime("%Y-%m-%d")
                daily_submissions[day] = int(count)
            except Exception:
                pass

        # ── 3. Topic breakdown ────────────────────────────────────
        topics_data = await _gql(client, _TOPICS_QUERY, {"username": lc_username})
        matched2 = (topics_data.get("data") or {}).get("matchedUser") or {}
        tag_counts = matched2.get("tagProblemCounts", {})

        topics: list[LeetCodeTopic] = []
        for category in ("fundamental", "intermediate", "advanced"):
            for tag in (tag_counts.get(category) or []):
                if tag.get("problemsSolved", 0) > 0:
                    topics.append(LeetCodeTopic(
                        topic=tag["tagName"],
                        solved_count=tag["problemsSolved"],
                    ))

    # ── Persist to DB ─────────────────────────────────────────────
    upsert_leetcode_profile(user_id, profile)
    replace_leetcode_topics(user_id, topics)

    activity_errors = 0
    for day, count in daily_submissions.items():
        if count <= 0:
            continue
        try:
            upsert_activity_event(
                user_id=user_id,
                platform="leetcode",
                activity="leetcode_problem",
                activity_date=day,
                activity_count=count,
                metadata={"count": count},
            )
        except Exception as ae:
            activity_errors += 1
            if activity_errors == 1:
                logger.error(f"[LeetCode] activity_events upsert failed for {lc_username} on {day}: {type(ae).__name__}: {ae}")

    if activity_errors:
        logger.warning(f"[LeetCode] {activity_errors} activity_events rows failed for {lc_username}")

    # ── Update platform_accounts ──────────────────────────────────
    db = get_db()
    db.table("platform_accounts").update(
        {"last_synced_at": datetime.now(timezone.utc).isoformat(), "is_verified": True}
    ).eq("user_id", user_id).eq("platform", "leetcode").execute()

    logger.info(
        f"[LeetCode] Sync complete for {lc_username}: "
        f"total={total_solved} easy={easy} medium={medium} hard={hard} "
        f"rating={contest_rating} days={len(daily_submissions)}"
    )
    return {
        "platform": "leetcode",
        "username": lc_username,
        "total_solved": total_solved,
        "topics": len(topics),
        "submission_days": len(daily_submissions),
    }


async def sync_all_leetcode() -> list:
    """Syncs every user with a LeetCode account linked."""
    db = get_db()
    accounts = (
        db.table("platform_accounts")
        .select("user_id, username")
        .eq("platform", "leetcode")
        .execute()
    )
    results = []
    for account in (accounts.data or []):
        try:
            result = await sync_leetcode_user(account["user_id"], account["username"])
            results.append(result)
        except Exception as e:
            logger.error(
                f"[LeetCode] Failed to sync user_id={account['user_id']} "
                f"({account['username']}): {e}"
            )
            results.append({"platform": "leetcode", "username": account["username"], "error": str(e)})
    return results
