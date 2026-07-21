"""
Codeforces Sync Service
=======================
Uses the official Codeforces API with HMAC-SHA512 signature authentication.
API credentials are read from settings (CF_API_KEY / CF_API_SECRET).

Fetches:
  - User info (rating, max_rating, rank, max_rank, contribution, friend_of_count)
  - User submissions (for activity_events)

Writes to:
  - codeforces_profiles
  - activity_events (platform=codeforces, activity=submission)
"""

import hashlib
import random
import time
from collections import defaultdict
from datetime import datetime, timezone

import httpx
from loguru import logger

from core.config import settings
from core.db_client import get_db
from models.codeforces import CodeforcesProfile
from repositories.codeforces_repository import upsert_codeforces_profile
from services.activity_service import upsert_activity_event

CF_API_BASE = "https://codeforces.com/api"
TIMEOUT = 20.0


def _signed_params(method: str, extra: dict) -> dict:
    """Build Codeforces API signed query parameters using plain SHA-512."""
    api_key = settings.CF_API_KEY
    api_secret = settings.CF_API_SECRET

    if not api_key or not api_secret:
        # Unauthenticated — lower rate limit but still works for public endpoints
        return extra

    rand = str(random.randint(100000, 999999))
    params = {**extra, "apiKey": api_key, "time": str(int(time.time()))}

    # Sort params alphabetically (case-insensitive key sort per CF docs)
    sorted_params = "&".join(
        f"{k}={v}" for k, v in sorted(params.items(), key=lambda x: x[0].lower())
    )
    # Codeforces uses plain SHA-512, NOT HMAC-SHA512
    hash_input = f"{rand}/{method}?{sorted_params}#{api_secret}"
    sig = hashlib.sha512(hash_input.encode("utf-8")).hexdigest()
    params["apiSig"] = f"{rand}{sig}"
    return params


async def _cf_get(client: httpx.AsyncClient, method: str, params: dict) -> dict:
    signed = _signed_params(method, params)
    resp = await client.get(f"{CF_API_BASE}/{method}", params=signed)
    if resp.status_code == 400:
        # Codeforces returns 400 for invalid handles or bad signatures
        try:
            detail = resp.json().get("comment", "Bad request")
        except Exception:
            detail = resp.text
        raise ValueError(f"Codeforces API rejected the request: {detail}. Check the username.")
    resp.raise_for_status()
    data = resp.json()
    if data.get("status") != "OK":
        raise ValueError(f"Codeforces API error: {data.get('comment', 'unknown')}")
    return data["result"]


async def sync_codeforces_user(user_id: str, cf_username: str) -> dict:
    """Full sync for one Codeforces user. Returns a summary dict."""
    logger.info(f"[Codeforces] Syncing {cf_username} for user {user_id}")

    async with httpx.AsyncClient(timeout=TIMEOUT) as client:
        # ── 1. User info ──────────────────────────────────────────
        users = await _cf_get(client, "user.info", {"handles": cf_username})
        user_data = users[0] if users else {}

        profile = CodeforcesProfile(
            current_rating=user_data.get("rating"),
            max_rating=user_data.get("maxRating"),
            current_rank=user_data.get("rank"),
            max_rank=user_data.get("maxRank"),
            contribution=user_data.get("contribution"),
            friend_of_count=user_data.get("friendOfCount"),
        )

        # ── 2. Contest history (count) ────────────────────────────
        try:
            rating_changes = await _cf_get(
                client, "user.rating", {"handle": cf_username}
            )
            profile.contests_attended = len(rating_changes)
        except Exception as e:
            logger.warning(f"[Codeforces] Could not fetch rating history for {cf_username}: {e}")
            profile.contests_attended = 0

        # ── 3. Submission history (last 10 000) ───────────────────
        try:
            submissions = await _cf_get(
                client, "user.status", {"handle": cf_username, "from": "1", "count": "10000"}
            )
        except Exception as e:
            logger.warning(f"[Codeforces] Could not fetch submissions for {cf_username}: {e}")
            submissions = []

    # Aggregate submissions per day
    daily_submissions: dict = defaultdict(int)
    for sub in submissions:
        ts = sub.get("creationTimeSeconds")
        if ts:
            day = datetime.utcfromtimestamp(int(ts)).strftime("%Y-%m-%d")
            daily_submissions[day] += 1

    # ── Persist ───────────────────────────────────────────────────
    upsert_codeforces_profile(user_id, profile)

    for day, count in daily_submissions.items():
        upsert_activity_event(
            user_id=user_id,
            platform="codeforces",
            activity="codeforces_problem",
            activity_date=day,
            activity_count=count,
            metadata={"count": count},
        )

    # ── Update platform_accounts ──────────────────────────────────
    db = get_db()
    db.table("platform_accounts").update(
        {"last_synced_at": datetime.now(timezone.utc).isoformat(), "is_verified": True}
    ).eq("user_id", user_id).eq("platform", "codeforces").execute()

    logger.info(
        f"[Codeforces] Sync complete for {cf_username}: "
        f"rating={profile.current_rating} contests={profile.contests_attended} "
        f"submission_days={len(daily_submissions)}"
    )
    return {
        "platform": "codeforces",
        "username": cf_username,
        "rating": profile.current_rating,
        "contests": profile.contests_attended,
        "submission_days": len(daily_submissions),
    }


async def sync_all_codeforces() -> list:
    """Syncs every user with a Codeforces account linked."""
    db = get_db()
    accounts = (
        db.table("platform_accounts")
        .select("user_id, username")
        .eq("platform", "codeforces")
        .execute()
    )
    results = []
    for account in (accounts.data or []):
        try:
            result = await sync_codeforces_user(account["user_id"], account["username"])
            results.append(result)
        except Exception as e:
            logger.error(
                f"[Codeforces] Failed to sync user_id={account['user_id']} "
                f"({account['username']}): {e}"
            )
            results.append({"platform": "codeforces", "username": account["username"], "error": str(e)})
    return results
