from pydantic import BaseModel
from typing import Optional


class CodeforcesProfile(BaseModel):
    current_rating: Optional[int] = None
    max_rating: Optional[int] = None
    current_rank: Optional[str] = None
    max_rank: Optional[str] = None
    contests_attended: Optional[int] = None
    contribution: Optional[int] = None
    friend_of_count: Optional[int] = None


class CodeforcesSyncResult(BaseModel):
    profile: CodeforcesProfile
    submission_dates: list = []   # list of date strings with submission counts
