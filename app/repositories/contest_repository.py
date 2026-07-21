from datetime import datetime
from typing import List, Dict, Any, Optional
from core.db_client import get_db
from models.contest import ContestCreate
from loguru import logger

def normalize_datetime(dt_val: Any) -> datetime:
    if isinstance(dt_val, str):
        # Replace Z with +00:00 for fromisoformat compatibility in python versions before 3.11
        # though 3.11+ supports Z natively.
        iso_str = dt_val.replace("Z", "+00:00")
        return datetime.fromisoformat(iso_str)
    elif isinstance(dt_val, datetime):
        return dt_val
    raise ValueError(f"Cannot normalize datetime: {dt_val}")

def lists_equal(l1: Optional[List[str]], l2: Optional[List[str]]) -> bool:
    if l1 is None and l2 is None:
        return True
    if l1 is None or l2 is None:
        return False
    return sorted(l1) == sorted(l2)

class ContestRepository:
    def __init__(self):
        self.db = get_db()

    async def bulk_upsert(self, contests: List[ContestCreate]) -> Dict[str, int]:
        """
        Inserts new contests and updates existing contests in Supabase using (platform, external_id) as the conflict key.
        Returns a dictionary with 'inserted', 'updated', and 'skipped' counts.
        """
        # Fetch existing keys to calculate stats (inserted vs updated)
        try:
            response = self.db.table("contests").select("platform, external_id").execute()
            existing_records = response.data or []
        except Exception as e:
            logger.error(f"Failed to fetch existing contests from database: {e}")
            raise e

        existing_keys = {
            (rec.get("platform"), rec.get("external_id"))
            for rec in existing_records
            if rec.get("platform") and rec.get("external_id")
        }

        upsert_data = []
        new_inserted = 0
        updated = 0
        skipped = 0

        for contest in contests:
            contest_dict = contest.model_dump(mode="json")
            platform = contest.platform
            ext_id = contest.external_id
            key = (platform, ext_id)

            if key in existing_keys:
                updated += 1
            else:
                new_inserted += 1

            contest_dict["updated_at"] = datetime.now().isoformat()
            upsert_data.append(contest_dict)

        if upsert_data:
            try:
                # Perform bulk upsert with conflict target (platform, external_id)
                self.db.table("contests").upsert(upsert_data, on_conflict="platform,external_id").execute()
            except Exception as e:
                logger.error(f"Failed to execute bulk upsert in Supabase: {e}")
                raise e

        return {
            "inserted": new_inserted,
            "updated": updated,
            "skipped": skipped
        }

    async def get_contests_for_current_month(self) -> List[Dict[str, Any]]:
        """
        Fetches all contests starting within the current calendar month from the database.
        """
        from datetime import timezone
        import calendar

        now = datetime.now(timezone.utc)
        start_of_month = datetime(now.year, now.month, 1, 0, 0, 0, tzinfo=timezone.utc)
        
        _, last_day = calendar.monthrange(now.year, now.month)
        end_of_month = datetime(now.year, now.month, last_day, 23, 59, 59, 999999, tzinfo=timezone.utc)

        try:
            response = self.db.table("contests")\
                .select("*")\
                .gte("start_time", start_of_month.isoformat())\
                .lte("start_time", end_of_month.isoformat())\
                .order("start_time", desc=False)\
                .execute()
            return response.data or []
        except Exception as e:
            logger.error(f"Failed to fetch current month's contests: {e}")
            raise e
