"""
GitHub Sync Service
====================
Uses httpx.AsyncClient with the GitHub REST API v3.
No SDK — raw HTTP calls only.

Fetches:
  - User profile (followers, following, repos, gists, bio, avatar)
  - All public repositories (stars, forks, language, description)
  - Language bytes across all non-fork repos
  - Contribution events (commits per day for the past year)

Writes to:
  - github_profiles
  - github_repositories
  - github_languages
  - activity_events (platform=github, activity=commit)
"""

import asyncio
from collections import defaultdict
from datetime import datetime, timezone
from typing import Optional

import httpx
from loguru import logger

from core.config import settings
from core.db_client import get_db
from models.github import GitHubProfile, GitHubRepository, GitHubLanguage
from repositories.github_repository import (
    upsert_github_profile,
    replace_github_repositories,
    replace_github_languages,
)
from services.activity_service import upsert_activity_event

GITHUB_API = "https://api.github.com"
TIMEOUT = 20.0


def _headers() -> dict:
    h = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if settings.GITHUB_TOKEN:
        h["Authorization"] = f"Bearer {settings.GITHUB_TOKEN}"
    return h


async def sync_github_user(user_id: str, github_username: str) -> dict:
    """
    Full sync for one user. Returns a summary dict.
    Raises on HTTP or parse errors — caller should catch.
    """
    logger.info(f"[GitHub] Syncing {github_username} for user {user_id}")

    async with httpx.AsyncClient(headers=_headers(), timeout=TIMEOUT) as client:
        # ── 1. User profile ──────────────────────────────────────
        r = await client.get(f"{GITHUB_API}/users/{github_username}")
        if r.status_code == 404:
            raise ValueError(f"GitHub user '{github_username}' not found. Please check the username on your Profile page.")
        r.raise_for_status()
        data = r.json()

        profile = GitHubProfile(
            followers=data.get("followers"),
            following=data.get("following"),
            public_repositories=data.get("public_repos"),
            public_gists=data.get("public_gists"),
            avatar_url=data.get("avatar_url"),
            bio=data.get("bio"),
        )

        # ── 2. Repositories (paginated up to 100) ────────────────
        repos_raw = []
        page = 1
        while True:
            resp = await client.get(
                f"{GITHUB_API}/users/{github_username}/repos",
                params={"per_page": 100, "page": page, "type": "all"},
            )
            resp.raise_for_status()
            batch = resp.json()
            if not batch:
                break
            repos_raw.extend(batch)
            if len(batch) < 100:
                break
            page += 1

        total_stars = sum(r.get("stargazers_count", 0) for r in repos_raw)
        total_forks = sum(r.get("forks_count", 0) for r in repos_raw)
        profile.total_stars = total_stars
        profile.total_forks = total_forks

        repos = [
            GitHubRepository(
                repository_name=r["name"],
                description=r.get("description"),
                language=r.get("language"),
                stars=r.get("stargazers_count", 0),
                forks=r.get("forks_count", 0),
                is_fork=r.get("fork", False),
                is_pinned=False,  # GitHub API doesn't expose pinned via REST
                repository_url=r.get("html_url"),
            )
            for r in repos_raw
        ]

        # ── 3. Language bytes (aggregate across non-fork repos) ──
        lang_bytes: dict = defaultdict(int)
        non_fork_repos = [r for r in repos_raw if not r.get("fork", False)]
        # Limit to 30 most-starred to avoid rate limits
        non_fork_repos.sort(key=lambda r: r.get("stargazers_count", 0), reverse=True)
        tasks = [
            client.get(f"{GITHUB_API}/repos/{github_username}/{r['name']}/languages")
            for r in non_fork_repos[:30]
        ]
        lang_responses = await asyncio.gather(*tasks, return_exceptions=True)
        for lr in lang_responses:
            if isinstance(lr, Exception):
                continue
            if lr.status_code == 200:
                for lang, bytes_count in lr.json().items():
                    lang_bytes[lang] += bytes_count

        languages = [
            GitHubLanguage(language=lang, bytes_of_code=bc)
            for lang, bc in sorted(lang_bytes.items(), key=lambda x: -x[1])
        ]

        # ── 4. Contributions calendar (past 365 days) ───────────
        daily_commits: dict = defaultdict(int)
        total_commits = 0
        contrib_fetched = False

        # Try fetching full 365-day contribution calendar
        try:
            contrib_resp = await client.get(
                f"https://github-contributions-api.deno.dev/{github_username}.json",
                timeout=10.0,
            )
            if contrib_resp.status_code == 200:
                cdata = contrib_resp.json()
                total_commits = cdata.get("totalContributions", 0)
                for week in cdata.get("contributions", []):
                    for day in week:
                        d_str = day.get("date")
                        cnt = day.get("contributionCount", 0)
                        if d_str and cnt > 0:
                            daily_commits[d_str] = cnt
                contrib_fetched = True
                logger.info(f"[GitHub] Fetched 365-day calendar for {github_username}: {total_commits} contributions across {len(daily_commits)} active days")
        except Exception as ce:
            logger.warning(f"[GitHub] Could not fetch deno contributions calendar for {github_username}: {ce}")

        # Fallback to Events API if deno API was unavailable
        if not contrib_fetched:
            page = 1
            while page <= 10:
                resp = await client.get(
                    f"{GITHUB_API}/users/{github_username}/events/public",
                    params={"per_page": 30, "page": page},
                )
                if resp.status_code != 200:
                    break
                events = resp.json()
                if not events:
                    break
                for event in events:
                    if event.get("type") == "PushEvent":
                        commit_count = event.get("payload", {}).get("size", 0)
                        created_at = event.get("created_at", "")
                        day = created_at[:10]  # "YYYY-MM-DD"
                        if day:
                            daily_commits[day] += commit_count
                            total_commits += commit_count
                page += 1

        profile.total_commits = total_commits

    # ── Compute contribution streak ────────────────────────────────
    from datetime import date, timedelta
    today = date.today()
    streak = 0
    current = today
    while True:
        if current.isoformat() in daily_commits:
            streak += 1
            current -= timedelta(days=1)
        else:
            break
    profile.contribution_streak = streak

    # ── Persist to DB ─────────────────────────────────────────────
    upsert_github_profile(user_id, profile)
    replace_github_repositories(user_id, repos)
    replace_github_languages(user_id, languages)

    # ── Write activity_events ──────────────────────────────────────
    for day, count in daily_commits.items():
        upsert_activity_event(
            user_id=user_id,
            platform="github",
            activity="github_commit",
            activity_date=day,
            activity_count=count,
            metadata={"commit_count": count},
        )

    # ── Update last_synced_at on platform_accounts ────────────────
    db = get_db()
    db.table("platform_accounts").update(
        {"last_synced_at": datetime.now(timezone.utc).isoformat(), "is_verified": True}
    ).eq("user_id", user_id).eq("platform", "github").execute()

    logger.info(
        f"[GitHub] Sync complete for {github_username}: "
        f"{len(repos)} repos, {len(languages)} languages, "
        f"{total_commits} commits, streak={streak}"
    )
    return {
        "platform": "github",
        "username": github_username,
        "total_commits": total_commits,
        "repositories": len(repos),
        "languages": len(languages),
        "streak": streak,
    }


async def sync_all_github() -> list:
    """
    Fetches all users with a GitHub account linked and syncs each one.
    Failures are logged per-user and do not stop other users.
    """
    db = get_db()
    accounts = (
        db.table("platform_accounts")
        .select("user_id, username")
        .eq("platform", "github")
        .execute()
    )
    results = []
    for account in (accounts.data or []):
        try:
            result = await sync_github_user(account["user_id"], account["username"])
            results.append(result)
        except Exception as e:
            logger.error(
                f"[GitHub] Failed to sync user_id={account['user_id']} "
                f"({account['username']}): {e}"
            )
            results.append({"platform": "github", "username": account["username"], "error": str(e)})
    return results
