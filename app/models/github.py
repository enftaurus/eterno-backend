from pydantic import BaseModel
from typing import Optional, List


class GitHubProfile(BaseModel):
    followers: Optional[int] = None
    following: Optional[int] = None
    public_repositories: Optional[int] = None
    public_gists: Optional[int] = None
    total_stars: Optional[int] = None
    total_forks: Optional[int] = None
    total_commits: Optional[int] = None
    contribution_streak: Optional[int] = None
    avatar_url: Optional[str] = None
    bio: Optional[str] = None


class GitHubRepository(BaseModel):
    repository_name: str
    description: Optional[str] = None
    language: Optional[str] = None
    stars: int = 0
    forks: int = 0
    is_fork: bool = False
    is_pinned: bool = False
    repository_url: Optional[str] = None


class GitHubLanguage(BaseModel):
    language: str
    bytes_of_code: int


class GitHubSyncResult(BaseModel):
    profile: GitHubProfile
    repositories: List[GitHubRepository] = []
    languages: List[GitHubLanguage] = []
    daily_commits: dict = {}   # date -> commit_count
