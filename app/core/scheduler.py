from datetime import datetime
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from services.contest_service import ContestService
from services.auth_service import cleanup_expired_otps
from loguru import logger

# Initialize AsyncIOScheduler
scheduler = AsyncIOScheduler()

async def sync_contests_job():
    """
    Job wrapper to execute Contest Service synchronization.
    Handles failures gracefully and logs execution status.
    """
    logger.info("Scheduler Triggered: Starting Contest Sync Job...")
    try:
        service = ContestService()
        result = await service.sync_all_contests()
        logger.info(f"Contest Sync Job finished successfully: {result}")
    except Exception as e:
        logger.error(f"Contest Sync Job failed with an error: {e}")

def cleanup_expired_otps_job():
    """
    Job wrapper to delete expired OTP records every 4 hours.
    """
    logger.info("Scheduler Triggered: Starting OTP Cleanup Job...")
    try:
        count = cleanup_expired_otps()
        logger.info(f"OTP Cleanup Job finished. Deleted {count} expired OTP(s).")
    except Exception as e:
        logger.error(f"OTP Cleanup Job failed: {e}")

def start_scheduler():
    """
    Starts the background scheduler and adds the synchronization job.
    The job is scheduled to run every 2 hours, with the first run starting immediately.
    """
    if not scheduler.running:
        logger.info("Starting background Contest Sync Scheduler...")
        # Run every 2 hours, start the first run immediately
        scheduler.add_job(
            sync_contests_job,
            trigger="interval",
            hours=2,
            id="contest_sync_job",
            replace_existing=True,
            next_run_time=datetime.now()
        )
        # Run OTP cleanup every 4 hours
        scheduler.add_job(
            cleanup_expired_otps_job,
            trigger="interval",
            hours=4,
            id="otp_cleanup_job",
            replace_existing=True,
        )
        scheduler.start()
        logger.info("Contest Sync Scheduler started successfully.")
    else:
        logger.warning("Contest Sync Scheduler is already running.")

def shutdown_scheduler():
    """
    Shuts down the background scheduler.
    """
    if scheduler.running:
        logger.info("Shutting down Contest Sync Scheduler...")
        scheduler.shutdown()
        logger.info("Contest Sync Scheduler shut down successfully.")
    else:
        logger.warning("Contest Sync Scheduler is not running.")
