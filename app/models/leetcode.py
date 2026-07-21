from pydantic import BaseModel
from typing import Optional, List, Dict


class LeetCodeProfile(BaseModel):
    ranking: Optional[int] = None
    contest_rating: Optional[float] = None
    contest_attended: Optional[int] = None
    easy_solved: Optional[int] = None
    medium_solved: Optional[int] = None
    hard_solved: Optional[int] = None
    total_solved: Optional[int] = None
    acceptance_rate: Optional[float] = None


class LeetCodeTopic(BaseModel):
    topic: str
    solved_count: int


class LeetCodeSyncResult(BaseModel):
    profile: LeetCodeProfile
    topics: List[LeetCodeTopic] = []
    submission_calendar: Dict[str, int] = {}   # date -> submission_count
