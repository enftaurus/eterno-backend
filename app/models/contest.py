from pydantic import BaseModel
from datetime import datetime
from typing import List, Optional

class ContestBase(BaseModel):
    platform: str
    contest_name: str
    contest_url: str
    start_time: datetime
    end_time: datetime
    duration: int
    has_solution_video: bool = False
    solution_video_url: Optional[str] = None
    external_id: str
    source: str = "tle"
    contest_type: Optional[str] = None
    division_types: Optional[List[str]] = None

class ContestCreate(ContestBase):
    pass
