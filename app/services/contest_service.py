import time
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from typing import Dict, Any, List
from loguru import logger

from models.contest import ContestCreate
from repositories.contest_repository import ContestRepository
from services.contest_fetchers import codeforces, leetcode, codechef, atcoder

class ContestService:
    def __init__(self):
        self.repository = ContestRepository()
        self.fetchers = {
            "codeforces": codeforces.fetch_contests,
            "leetcode": leetcode.fetch_contests,
            "codechef": codechef.fetch_contests,
            "atcoder": atcoder.fetch_contests,
        }

    async def sync_all_contests(self) -> Dict[str, Any]:
        """
        Orchestrates fetching contests from all supported platforms, normalizes,
        validates, deduplicates, and saves them to the repository.
        """
        start_time = time.time()
        logger.info("Contest Synchronization Job Started")

        # Determine date range (past 20 days to next 45 days, as in tester.py)
        tz = ZoneInfo("Asia/Kolkata")
        today = datetime.now(tz)
        start_dt = today - timedelta(days=20)
        end_dt = today + timedelta(days=45)

        total_fetched = 0
        total_invalid_skipped = 0
        all_normalized_dicts: List[Dict[str, Any]] = []
        platform_stats = {}

        # 1. Fetch from each platform
        for platform_name, fetcher_func in self.fetchers.items():
            logger.info(f"Platform currently syncing: {platform_name}")
            try:
                platform_contests = fetcher_func(start_dt, end_dt)
                fetched_count = len(platform_contests)
                total_fetched += fetched_count
                platform_stats[platform_name] = fetched_count
                logger.info(f"Fetched {fetched_count} contests from {platform_name}")
                all_normalized_dicts.extend(platform_contests)
            except Exception as e:
                logger.error(f"Error fetching contests for platform {platform_name}: {e}")
                platform_stats[platform_name] = "FAILED"

        # 2. Validate and deduplicate
        validated_contests: Dict[tuple, ContestCreate] = {}
        for c_dict in all_normalized_dicts:
            try:
                # Validation using Pydantic
                contest_model = ContestCreate(**c_dict)
                key = (contest_model.platform, contest_model.external_id)
                # Deduplication by platform + external_id
                validated_contests[key] = contest_model
            except Exception as val_err:
                logger.warning(f"Invalid record skipped: {c_dict.get('contest_name', 'Unknown Name')}. Error: {val_err}")
                total_invalid_skipped += 1

        # 3. Save to database via repository
        inserted_count = 0
        updated_count = 0
        skipped_count = 0
        
        contests_list = list(validated_contests.values())
        if contests_list:
            try:
                db_stats = await self.repository.bulk_upsert(contests_list)
                inserted_count = db_stats.get("inserted", 0)
                updated_count = db_stats.get("updated", 0)
                skipped_count = db_stats.get("skipped", 0)
            except Exception as db_err:
                logger.error(f"Failed to upsert contests in database: {db_err}")
                raise db_err
        else:
            logger.info("No valid contests to upsert.")

        execution_time = time.time() - start_time
        
        # Log all the synchronization statistics as required
        logger.info("Contest Synchronization Job Finished")
        logger.info(f"Total Execution Time: {execution_time:.2f} seconds")
        logger.info(f"Platform Fetch Counts: {platform_stats}")
        logger.info(f"Total Contests Fetched: {total_fetched}")
        logger.info(f"New Contests Inserted: {inserted_count}")
        logger.info(f"Contests Updated: {updated_count}")
        logger.info(f"Contests Unchanged (Skipped): {skipped_count}")
        logger.info(f"Invalid Records Skipped: {total_invalid_skipped}")

        return {
            "success": True,
            "total_fetched": total_fetched,
            "inserted": inserted_count,
            "updated": updated_count,
            "skipped": skipped_count,
            "invalid_skipped": total_invalid_skipped,
            "execution_time_sec": execution_time,
            "platform_stats": platform_stats
        }
