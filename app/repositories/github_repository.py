from datetime import datetime, timezone
from typing import Optional
from loguru import logger

from core.db_client import get_db
from models.github import GitHubProfile, GitHubRepository, GitHubLanguage


def upsert_github_profile(user_id: str, profile: GitHubProfile) -> None:
    """Insert or update a user's GitHub profile row."""
    db = get_db()
    now = datetime.now(timezone.utc).isoformat()
    row = {
        "user_id": user_id,
        "followers": profile.followers,
        "following": profile.following,
        "public_repositories": profile.public_repositories,
        "public_gists": profile.public_gists,
        "total_stars": profile.total_stars,
        "total_forks": profile.total_forks,
        "total_commits": profile.total_commits,
        "contribution_streak": profile.contribution_streak,
        "avatar_url": profile.avatar_url,
        "bio": profile.bio,
        "updated_at": now,
    }
    db.table("github_profiles").upsert(row, on_conflict="user_id").execute()
    logger.debug(f"[GitHub] Profile upserted for user {user_id}")


def replace_github_repositories(user_id: str, repos: list[GitHubRepository]) -> None:
    """Delete old repo records and insert fresh ones (idempotent)."""
    db = get_db()
    db.table("github_repositories").delete().eq("user_id", user_id).execute()
    if not repos:
        return
    rows = [
        {
            "user_id": user_id,
            "repository_name": r.repository_name,
            "description": r.description,
            "language": r.language,
            "stars": r.stars,
            "forks": r.forks,
            "is_fork": r.is_fork,
            "is_pinned": r.is_pinned,
            "repository_url": r.repository_url,
        }
        for r in repos
    ]
    db.table("github_repositories").insert(rows).execute()
    logger.debug(f"[GitHub] {len(rows)} repositories saved for user {user_id}")


def replace_github_languages(user_id: str, languages: list[GitHubLanguage]) -> None:
    """Delete old language records and insert fresh ones (idempotent)."""
    db = get_db()
    db.table("github_languages").delete().eq("user_id", user_id).execute()
    if not languages:
        return
    rows = [
        {"user_id": user_id, "language": lang.language, "bytes_of_code": lang.bytes_of_code}
        for lang in languages
    ]
    db.table("github_languages").insert(rows).execute()
    logger.debug(f"[GitHub] {len(rows)} language entries saved for user {user_id}")


def get_github_profile(user_id: str) -> Optional[dict]:
    db = get_db()
    resp = db.table("github_profiles").select("*").eq("user_id", user_id).execute()
    return resp.data[0] if resp.data else None


async def get_github_repositories(user_id: str) -> list:
    import asyncio, httpx, re
    from core.config import settings

    db = get_db()
    resp = (
        db.table("github_repositories")
        .select("*")
        .eq("user_id", user_id)
        .execute()
    )
    repos = resp.data or []
    if not repos:
        return []

    acct = (
        db.table("platform_accounts")
        .select("username")
        .eq("user_id", user_id)
        .eq("platform", "github")
        .execute()
    )
    username = acct.data[0]["username"] if acct.data else None

    if not username:
        for r in repos:
            r["commit_count"] = 0
        return repos[:7]

    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if settings.GITHUB_TOKEN:
        headers["Authorization"] = f"Bearer {settings.GITHUB_TOKEN}"

    async def _fetch_repo_commits(client, repo):
        name = repo.get("repository_name")
        try:
            r = await client.get(
                f"https://api.github.com/repos/{username}/{name}/commits",
                params={"author": username, "per_page": 1},
            )
            if r.status_code == 200:
                link = r.headers.get("Link", "")
                if 'rel="last"' in link:
                    m = re.search(r'[?&]page=(\d+)[^>]*>;\s*rel="last"', link)
                    if m:
                        repo["commit_count"] = int(m.group(1))
                        return
                data = r.json()
                repo["commit_count"] = len(data) if isinstance(data, list) else 0
            else:
                repo["commit_count"] = 0
        except Exception:
            repo["commit_count"] = 0

    try:
        async with httpx.AsyncClient(headers=headers, timeout=10.0) as client:
            await asyncio.gather(*[_fetch_repo_commits(client, repo) for repo in repos])
    except Exception as e:
        logger.warning(f"[GitHub Repos] Could not fetch commit counts: {e}")
        for r in repos:
            if "commit_count" not in r:
                r["commit_count"] = 0

    # Rank by commit count descending, then stars descending
    repos.sort(key=lambda r: (r.get("commit_count", 0), r.get("stars", 0)), reverse=True)
    return repos[:7]


def get_github_languages(user_id: str) -> list:
    db = get_db()
    resp = (
        db.table("github_languages")
        .select("*")
        .eq("user_id", user_id)
        .order("bytes_of_code", desc=True)
        .execute()
    )
    return resp.data or []
