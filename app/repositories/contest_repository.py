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
        Inserts new contests and updates existing contests in Supabase by matching them.
        Returns a dictionary with 'inserted', 'updated', and 'skipped' counts.
        """
        # Fetch all existing contests
        try:
            response = self.db.table("contests").select(
                "id, platform, external_id, contest_name, contest_url, start_time, end_time, duration, has_solution_video, solution_video_url, contest_type, division_types"
            ).execute()
            existing_records = response.data or []
        except Exception as e:
            logger.error(f"Failed to fetch existing contests from database: {e}")
            raise e

        # Index existing records by (platform, external_id)
        existing_map = {}
        for rec in existing_records:
            platform = rec.get("platform")
            ext_id = rec.get("external_id")
            if platform and ext_id:
                existing_map[(platform, ext_id)] = rec

        upsert_data = []
        new_inserted = 0
        updated = 0
        skipped = 0

        for contest in contests:
            contest_dict = contest.model_dump(mode="json")
            platform = contest.platform
            ext_id = contest.external_id
            key = (platform, ext_id)

            if key in existing_map:
                existing = existing_map[key]
                # Compare fields to check if there are changes
                changed = False

                # Basic fields comparisons
                if contest_dict.get("contest_name") != existing.get("contest_name"):
                    changed = True
                elif contest_dict.get("contest_url") != existing.get("contest_url"):
                    changed = True
                elif contest_dict.get("duration") != existing.get("duration"):
                    changed = True
                elif contest_dict.get("has_solution_video") != existing.get("has_solution_video"):
                    changed = True
                elif contest_dict.get("solution_video_url") != existing.get("solution_video_url"):
                    changed = True
                elif contest_dict.get("contest_type") != existing.get("contest_type"):
                    changed = True
                elif not lists_equal(contest_dict.get("division_types"), existing.get("division_types")):
                    changed = True
                else:
                    # Compare timezone-aware datetimes
                    try:
                        new_start = normalize_datetime(contest.start_time)
                        exist_start = normalize_datetime(existing.get("start_time"))
                        new_end = normalize_datetime(contest.end_time)
                        exist_end = normalize_datetime(existing.get("end_time"))
                        if new_start != exist_start or new_end != exist_end:
                            changed = True
                    except Exception as e:
                        logger.warning(f"Error comparing datetimes for contest {contest.contest_name}: {e}")
                        changed = True

                if changed:
                    # Map the primary key for the upsert operation to trigger an update
                    contest_dict["id"] = existing["id"]
                    # Retain the created_at timestamp
                    if "created_at" in existing:
                        contest_dict["created_at"] = existing["created_at"]
                    # Update updated_at timestamp to now
                    contest_dict["updated_at"] = datetime.now().isoformat()
                    upsert_data.append(contest_dict)
                    updated += 1
                else:
                    skipped += 1
            else:
                # Contest is new, let the database generate ID and created_at/updated_at
                contest_dict["updated_at"] = datetime.now().isoformat()
                upsert_data.append(contest_dict)
                new_inserted += 1

        if upsert_data:
            try:
                # Perform bulk upsert on target primary key 'id'
                self.db.table("contests").upsert(upsert_data, on_conflict="id").execute()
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
