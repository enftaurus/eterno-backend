from datetime import datetime
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from services.contest_service import ContestService
from services.auth_service import cleanup_expired_otps
from loguru import logger

# Initialize AsyncIOScheduler
scheduler = AsyncIOScheduler()


# ─────────────────────────────────────────
# Contest Sync Job (every 2 hours)
# ─────────────────────────────────────────

async def sync_contests_job():
    """Job wrapper to execute Contest Service synchronization."""
    logger.info("Scheduler Triggered: Starting Contest Sync Job...")
    try:
        service = ContestService()
        result = await service.sync_all_contests()
        logger.info(f"Contest Sync Job finished successfully: {result}")
    except Exception as e:
        logger.error(f"Contest Sync Job failed with an error: {e}")


# ─────────────────────────────────────────
# OTP Cleanup Job (every 4 hours)
# ─────────────────────────────────────────

def cleanup_expired_otps_job():
    """Job wrapper to delete expired OTP records every 4 hours."""
    logger.info("Scheduler Triggered: Starting OTP Cleanup Job...")
    try:
        count = cleanup_expired_otps()
        logger.info(f"OTP Cleanup Job finished. Deleted {count} expired OTP(s).")
    except Exception as e:
        logger.error(f"OTP Cleanup Job failed: {e}")


# ─────────────────────────────────────────
# GitHub Sync Job (every 6 hours)
# ─────────────────────────────────────────

async def sync_github_job():
    """Syncs GitHub data for every linked user. One failure never blocks others."""
    logger.info("Scheduler Triggered: Starting GitHub Sync Job...")
    try:
        from services.platform_sync.github_sync import sync_all_github
        results = await sync_all_github()
        ok = sum(1 for r in results if "error" not in r)
        fail = len(results) - ok
        logger.info(f"GitHub Sync Job finished: {ok} succeeded, {fail} failed.")
    except Exception as e:
        logger.error(f"GitHub Sync Job failed: {e}")


# ─────────────────────────────────────────
# LeetCode Sync Job (every 6 hours)
# ─────────────────────────────────────────

async def sync_leetcode_job():
    """Syncs LeetCode data for every linked user."""
    logger.info("Scheduler Triggered: Starting LeetCode Sync Job...")
    try:
        from services.platform_sync.leetcode_sync import sync_all_leetcode
        results = await sync_all_leetcode()
        ok = sum(1 for r in results if "error" not in r)
        fail = len(results) - ok
        logger.info(f"LeetCode Sync Job finished: {ok} succeeded, {fail} failed.")
    except Exception as e:
        logger.error(f"LeetCode Sync Job failed: {e}")


# ─────────────────────────────────────────
# Codeforces Sync Job (every 6 hours)
# ─────────────────────────────────────────

async def sync_codeforces_job():
    """Syncs Codeforces data for every linked user."""
    logger.info("Scheduler Triggered: Starting Codeforces Sync Job...")
    try:
        from services.platform_sync.codeforces_sync import sync_all_codeforces
        results = await sync_all_codeforces()
        ok = sum(1 for r in results if "error" not in r)
        fail = len(results) - ok
        logger.info(f"Codeforces Sync Job finished: {ok} succeeded, {fail} failed.")
    except Exception as e:
        logger.error(f"Codeforces Sync Job failed: {e}")


# ─────────────────────────────────────────
# Developer Score Refresh Job (every 6 hours, after platform syncs)
# ─────────────────────────────────────────

async def refresh_all_scores_job():
    """Recomputes developer scores for all users after platform syncs."""
    logger.info("Scheduler Triggered: Starting Developer Score Refresh Job...")
    try:
        from core.db_client import get_db
        from services.developer_score import compute_developer_score
        db = get_db()
        users = db.table("users").select("id").execute()
        ok = 0
        for user in (users.data or []):
            try:
                compute_developer_score(user["id"])
                ok += 1
            except Exception as e:
                logger.error(f"Score refresh failed for user {user['id']}: {e}")
        logger.info(f"Developer Score Refresh Job finished: {ok} users updated.")
    except Exception as e:
        logger.error(f"Developer Score Refresh Job failed: {e}")


# ─────────────────────────────────────────
# Start / Shutdown
# ─────────────────────────────────────────

def start_scheduler():
    """Starts the background scheduler and registers all jobs."""
    if not scheduler.running:
        logger.info("Starting Eterno Background Scheduler...")

        # Contest sync — every 2 hours, run immediately on startup
        scheduler.add_job(
            sync_contests_job,
            trigger="interval",
            hours=2,
            id="contest_sync_job",
            replace_existing=True,
            next_run_time=datetime.now()
        )

        # OTP cleanup — every 4 hours
        scheduler.add_job(
            cleanup_expired_otps_job,
            trigger="interval",
            hours=4,
            id="otp_cleanup_job",
            replace_existing=True,
        )

        # GitHub sync — every 6 hours
        scheduler.add_job(
            sync_github_job,
            trigger="interval",
            hours=6,
            id="github_sync_job",
            replace_existing=True,
        )

        # LeetCode sync — every 6 hours (offset 2h so jobs don't all fire together)
        scheduler.add_job(
            sync_leetcode_job,
            trigger="interval",
            hours=6,
            id="leetcode_sync_job",
            replace_existing=True,
        )

        # Codeforces sync — every 6 hours (offset 4h)
        scheduler.add_job(
            sync_codeforces_job,
            trigger="interval",
            hours=6,
            id="codeforces_sync_job",
            replace_existing=True,
        )

        # Developer score refresh — every 6 hours (fires after platform syncs)
        scheduler.add_job(
            refresh_all_scores_job,
            trigger="interval",
            hours=6,
            id="score_refresh_job",
            replace_existing=True,
        )

        scheduler.start()
        logger.info("Eterno Background Scheduler started successfully with all jobs.")
    else:
        logger.warning("Scheduler is already running.")


def shutdown_scheduler():
    """Shuts down the background scheduler."""
    if scheduler.running:
        logger.info("Shutting down Eterno Background Scheduler...")
        scheduler.shutdown()
        logger.info("Scheduler shut down successfully.")
    else:
        logger.warning("Scheduler is not running.")
