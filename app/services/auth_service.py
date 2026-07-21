import random
import hashlib
from datetime import datetime, timezone, timedelta
from typing import Optional

import bcrypt
import jwt
from loguru import logger

from core.config import settings
from core.db_client import get_db
from models.user import SignupRequest, PlatformUsernamesRequest
from services.email_service import send_otp_email, send_password_reset_email
from services import login_service


# ─────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────

def _hash_password(plain: str) -> str:
    return bcrypt.hashpw(plain.encode(), bcrypt.gensalt()).decode()


def _verify_password(plain: str, hashed: str) -> bool:
    return bcrypt.checkpw(plain.encode(), hashed.encode())


def _hash_otp(otp: str) -> str:
    """SHA-256 hash of the OTP for safe storage."""
    return hashlib.sha256(otp.encode()).hexdigest()


def _generate_jwt(user_id: str) -> str:
    payload = {
        "sub": user_id,
        "exp": datetime.now(timezone.utc) + timedelta(hours=24),
        "iat": datetime.now(timezone.utc),
    }
    return jwt.encode(payload, settings.JWT_SECRET, algorithm="HS256")


def decode_jwt(token: str) -> Optional[dict]:
    try:
        return jwt.decode(token, settings.JWT_SECRET, algorithms=["HS256"])
    except jwt.ExpiredSignatureError:
        return None
    except jwt.InvalidTokenError:
        return None


# ─────────────────────────────────────────
# Signup
# ─────────────────────────────────────────

async def signup(data: SignupRequest) -> dict:
    db = get_db()
    email = data.email  # derived: roll_number@vce.ac.in

    # Check if email already exists in users or pending_users
    existing_user = db.table("users").select("id").eq("email", email).execute()
    if existing_user.data:
        raise ValueError("An account with this roll number already exists.")

    existing_pending = db.table("pending_users").select("id").eq("email", email).execute()
    if existing_pending.data:
        # Delete old pending record and re-send OTP
        db.table("pending_users").delete().eq("email", email).execute()

    # Insert into pending_users
    pending_row = {
        "full_name": data.full_name,
        "email": email,
        "password_hash": _hash_password(data.password),
        "college": data.college,
        "branch": data.branch,
        "graduation_year": data.graduation_year,
        "roll_number": data.roll_number,
    }
    pending_resp = db.table("pending_users").insert(pending_row).execute()
    pending_user_id = pending_resp.data[0]["id"]

    # Generate 6-digit OTP
    otp = str(random.randint(100000, 999999))
    expires_at = datetime.now(timezone.utc) + timedelta(minutes=5)

    # Store hashed OTP (with both email and roll_number for flexible lookup)
    otp_row = {
        "email": email,
        "roll_number": data.roll_number,
        "otp_hash": _hash_otp(otp),
        "purpose": "email_verification",
        "expires_at": expires_at.isoformat(),
        "pending_user_id": pending_user_id,
    }
    db.table("email_otps").insert(otp_row).execute()

    # Send OTP email
    send_otp_email(email, otp, data.full_name)

    logger.info(f"Signup initiated for {email}. OTP sent.")
    return {"message": f"OTP sent to {email}. Please verify within 5 minutes."}


# ─────────────────────────────────────────
# OTP Verification
# ─────────────────────────────────────────

async def verify_otp(roll_number: str, otp: str) -> dict:
    db = get_db()
    now = datetime.now(timezone.utc)

    # Fetch latest unverified OTP for this roll number
    otp_resp = (
        db.table("email_otps")
        .select("*")
        .eq("roll_number", roll_number)
        .eq("verified", False)
        .eq("purpose", "email_verification")
        .order("created_at", desc=True)
        .limit(1)
        .execute()
    )

    if not otp_resp.data:
        raise ValueError("No pending OTP found for this roll number. Please sign up again.")

    otp_record = otp_resp.data[0]

    # Check expiry
    expires_at = datetime.fromisoformat(otp_record["expires_at"])
    if now > expires_at:
        raise ValueError("OTP has expired. Please sign up again to receive a new OTP.")

    # Check attempt limit
    if otp_record["attempts"] >= 5:
        raise ValueError("Too many failed attempts. Please sign up again.")

    # Verify OTP hash
    if _hash_otp(otp) != otp_record["otp_hash"]:
        # Increment attempts
        db.table("email_otps").update({"attempts": otp_record["attempts"] + 1}).eq("id", otp_record["id"]).execute()
        remaining = 4 - otp_record["attempts"]
        raise ValueError(f"Invalid OTP. {remaining} attempt(s) remaining.")

    # OTP is valid — fetch pending user
    pending_resp = db.table("pending_users").select("*").eq("id", otp_record["pending_user_id"]).execute()
    if not pending_resp.data:
        raise ValueError("Pending registration not found. Please sign up again.")

    pending = pending_resp.data[0]

    # Move pending_user → users
    user_row = {
        "full_name": pending["full_name"],
        "email": pending["email"],
        "password_hash": pending["password_hash"],
        "college": pending["college"],
        "branch": pending["branch"],
        "graduation_year": pending["graduation_year"],
        "roll_number": pending["roll_number"],
    }
    user_resp = db.table("users").insert(user_row).execute()
    user_id = user_resp.data[0]["id"]

    # Seed user_stats row
    db.table("user_stats").insert({"user_id": user_id}).execute()

    # Mark OTP verified
    db.table("email_otps").update({"verified": True}).eq("id", otp_record["id"]).execute()

    # Clean up pending_users
    db.table("pending_users").delete().eq("id", pending["id"]).execute()

    logger.info(f"User {roll_number} verified and created with id {user_id}")
    return {"message": "Registration successful! You can now log in."}


# ─────────────────────────────────────────
# Login
# ─────────────────────────────────────────

async def login(
    roll_number: str,
    password: str,
    ip_address: Optional[str] = None,
    user_agent_string: Optional[str] = None,
) -> dict:
    db = get_db()

    user_resp = (
        db.table("users")
        .select("id, password_hash, full_name")
        .eq("roll_number", roll_number)
        .execute()
    )
    if not user_resp.data:
        raise ValueError("Invalid roll number or password.")

    user = user_resp.data[0]

    if not _verify_password(password, user["password_hash"]):
        raise ValueError("Invalid roll number or password.")

    token = _generate_jwt(user["id"])

    # Record session + compute streak (non-blocking — errors are logged, not raised)
    try:
        login_stats = login_service.record_login(
            user_id=user["id"],
            ip_address=ip_address,
            user_agent_string=user_agent_string,
        )
    except Exception as e:
        logger.error(f"Login tracking failed for {roll_number}: {e}")
        login_stats = {}

    logger.info(f"User {roll_number} logged in successfully.")
    return {
        "access_token": token,
        "token_type": "bearer",
        "full_name": user["full_name"],
        "login_stats": login_stats,
    }


# ─────────────────────────────────────────
# Platform Usernames
# ─────────────────────────────────────────

async def save_platform_usernames(user_id: str, data: PlatformUsernamesRequest) -> dict:
    db = get_db()

    platform_map = {
        "leetcode": ("leetcode", "https://leetcode.com/{}"),
        "codeforces": ("codeforces", "https://codeforces.com/profile/{}"),
        "github": ("github", "https://github.com/{}"),
    }

    saved = []
    newly_added = []
    for field, (platform_name, url_template) in platform_map.items():
        username = getattr(data, field)
        if not username:
            continue

        profile_url = url_template.format(username)
        existing = (
            db.table("platform_accounts")
            .select("id, username")
            .eq("user_id", user_id)
            .eq("platform", platform_name)
            .execute()
        )

        if existing.data:
            old_username = existing.data[0].get("username", "")
            db.table("platform_accounts").update(
                {"username": username, "profile_url": profile_url, "is_verified": False}
            ).eq("id", existing.data[0]["id"]).execute()
            if old_username != username:
                newly_added.append((platform_name, username))
        else:
            db.table("platform_accounts").insert(
                {
                    "user_id": user_id,
                    "platform": platform_name,
                    "username": username,
                    "profile_url": profile_url,
                }
            ).execute()
            newly_added.append((platform_name, username))
        saved.append(platform_name)

    # Trigger immediate async sync for newly added/changed platforms
    if newly_added:
        import asyncio
        asyncio.create_task(_run_immediate_sync(user_id, newly_added))

    logger.info(f"Platform usernames saved for user {user_id}: {saved}")
    return {"message": "Platform profiles saved.", "updated": saved}


async def _run_immediate_sync(user_id: str, platforms: list) -> None:
    """Fire-and-forget sync for newly linked platforms."""
    from services.platform_sync import github_sync, leetcode_sync, codeforces_sync
    from services.developer_score import compute_developer_score

    sync_map = {
        "github": github_sync.sync_github_user,
        "leetcode": leetcode_sync.sync_leetcode_user,
        "codeforces": codeforces_sync.sync_codeforces_user,
    }
    for platform_name, username in platforms:
        fn = sync_map.get(platform_name)
        if fn:
            try:
                await fn(user_id, username)
                logger.info(f"Immediate sync complete for {platform_name}/{username}")
            except Exception as e:
                logger.error(f"Immediate sync failed for {platform_name}/{username}: {e}")
    try:
        compute_developer_score(user_id)
    except Exception as e:
        logger.error(f"Developer score computation failed after sync: {e}")


# ─────────────────────────────────────────
# Profile
# ─────────────────────────────────────────

async def get_profile(user_id: str) -> dict:
    """
    Returns the user's basic info, linked platform usernames, and user_stats.
    Frontend uses this after login to decide whether to show the profile
    setup page (missing platforms) or the main dashboard.
    """
    db = get_db()

    user_resp = (
        db.table("users")
        .select("id, full_name, email, roll_number, college, branch, graduation_year, created_at")
        .eq("id", user_id)
        .single()
        .execute()
    )
    if not user_resp.data:
        raise ValueError("User not found.")

    user = user_resp.data

    # Fetch linked platform accounts
    platforms_resp = (
        db.table("platform_accounts")
        .select("platform, username, profile_url, is_verified, last_synced_at")
        .eq("user_id", user_id)
        .execute()
    )
    platforms = {row["platform"]: row for row in (platforms_resp.data or [])}

    # Fetch user_stats for streak / score data
    stats_resp = (
        db.table("user_stats")
        .select("developer_score, current_streak, longest_streak, total_logins, last_login, total_active_days")
        .eq("user_id", user_id)
        .execute()
    )
    stats = stats_resp.data[0] if stats_resp.data else {}

    return {
        "id": user["id"],
        "full_name": user["full_name"],
        "email": user["email"],
        "roll_number": user["roll_number"],
        "college": user["college"],
        "branch": user["branch"],
        "graduation_year": user["graduation_year"],
        "member_since": user["created_at"],
        "platforms": {
            "leetcode": platforms.get("leetcode", {}).get("username"),
            "codeforces": platforms.get("codeforces", {}).get("username"),
            "github": platforms.get("github", {}).get("username"),
        },
        "platform_details": {
            p: {
                "username": v.get("username"),
                "is_verified": v.get("is_verified"),
                "last_synced_at": v.get("last_synced_at"),
                "profile_url": v.get("profile_url"),
            }
            for p, v in platforms.items()
        },
        "profile_complete": all([
            platforms.get("leetcode"),
            platforms.get("codeforces"),
            platforms.get("github"),
        ]),
        "stats": {
            "developer_score": stats.get("developer_score", 0),
            "current_streak": stats.get("current_streak", 0),
            "longest_streak": stats.get("longest_streak", 0),
            "total_logins": stats.get("total_logins", 0),
            "last_login": stats.get("last_login"),
            "total_active_days": stats.get("total_active_days", 0),
        },
    }


# ─────────────────────────────────────────
# OTP Cleanup (called by scheduler)
# ─────────────────────────────────────────

def cleanup_expired_otps() -> int:
    """Deletes all expired OTP records. Returns count deleted."""
    db = get_db()
    now = datetime.now(timezone.utc).isoformat()
    result = db.table("email_otps").delete().lt("expires_at", now).execute()
    count = len(result.data) if result.data else 0
    logger.info(f"OTP cleanup: deleted {count} expired OTP record(s).")
    return count


# ─────────────────────────────────────────
# Forgot Password
# ─────────────────────────────────────────

async def forgot_password(roll_number: str) -> dict:
    """
    Sends a password-reset OTP to <roll_number>@vce.ac.in.
    Silently succeeds even if roll number is not found
    (to avoid user enumeration attacks).
    """
    db = get_db()
    email = f"{roll_number}@vce.ac.in"

    user_resp = (
        db.table("users")
        .select("id, full_name")
        .eq("roll_number", roll_number)
        .execute()
    )
    if not user_resp.data:
        # Don't reveal whether the roll number exists
        logger.warning(f"Password reset requested for unknown roll number: {roll_number}")
        return {"message": f"If {email} is registered, an OTP has been sent."}

    user = user_resp.data[0]

    # Invalidate any existing unused password_reset OTPs for this roll number
    db.table("email_otps").update({"verified": True}).eq(
        "roll_number", roll_number
    ).eq("purpose", "password_reset").eq("verified", False).execute()

    # Generate new OTP
    otp = str(random.randint(100000, 999999))
    expires_at = datetime.now(timezone.utc) + timedelta(minutes=5)

    otp_row = {
        "email": email,
        "roll_number": roll_number,
        "otp_hash": _hash_otp(otp),
        "purpose": "password_reset",
        "expires_at": expires_at.isoformat(),
        "pending_user_id": None,   # no pending user for password reset
    }
    db.table("email_otps").insert(otp_row).execute()

    send_password_reset_email(email, otp, user["full_name"])

    logger.info(f"Password reset OTP sent to {email}")
    return {"message": f"If {email} is registered, an OTP has been sent."}


# ─────────────────────────────────────────
# Reset Password
# ─────────────────────────────────────────

async def reset_password(roll_number: str, otp: str, new_password: str) -> dict:
    """
    Verifies the password-reset OTP and updates the user's password.
    """
    db = get_db()
    now = datetime.now(timezone.utc)

    # Fetch latest unverified password_reset OTP for this roll number
    otp_resp = (
        db.table("email_otps")
        .select("*")
        .eq("roll_number", roll_number)
        .eq("verified", False)
        .eq("purpose", "password_reset")
        .order("created_at", desc=True)
        .limit(1)
        .execute()
    )

    if not otp_resp.data:
        raise ValueError("No active password reset request found. Please request a new OTP.")

    otp_record = otp_resp.data[0]

    # Check expiry
    expires_at = datetime.fromisoformat(otp_record["expires_at"])
    if now > expires_at:
        raise ValueError("OTP has expired. Please request a new one.")

    # Check attempt limit
    if otp_record["attempts"] >= 5:
        raise ValueError("Too many failed attempts. Please request a new OTP.")

    # Verify hash
    if _hash_otp(otp) != otp_record["otp_hash"]:
        db.table("email_otps").update(
            {"attempts": otp_record["attempts"] + 1}
        ).eq("id", otp_record["id"]).execute()
        remaining = 4 - otp_record["attempts"]
        raise ValueError(f"Invalid OTP. {remaining} attempt(s) remaining.")

    # OTP valid — update password
    new_hash = _hash_password(new_password)
    db.table("users").update({"password_hash": new_hash}).eq(
        "roll_number", roll_number
    ).execute()

    # Mark OTP used
    db.table("email_otps").update({"verified": True}).eq("id", otp_record["id"]).execute()

    logger.info(f"Password reset successful for roll number {roll_number}")
    return {"message": "Password reset successful. You can now log in with your new password."}
