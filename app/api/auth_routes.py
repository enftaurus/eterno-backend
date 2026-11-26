from fastapi import APIRouter, HTTPException, Depends, Request, Response, status
from loguru import logger

from models.user import (
    SignupRequest,
    OTPVerifyRequest,
    LoginRequest,
    TokenResponse,
    PlatformUsernamesRequest,
    ForgotPasswordRequest,
    ResetPasswordRequest,
)
from services import auth_service
from services.auth_service import decode_jwt

router = APIRouter(prefix="/auth", tags=["auth"])

COOKIE_NAME = "access_token"
COOKIE_MAX_AGE = 60 * 60 * 24  # 24 hours in seconds


# ─────────────────────────────────────────
# JWT cookie dependency
# ─────────────────────────────────────────

def get_current_user_id(request: Request) -> str:
    """
    Reads the JWT from the HttpOnly 'access_token' cookie.
    The browser sends this automatically on every request — the frontend
    never has to handle the token manually.
    """
    token = request.cookies.get(COOKIE_NAME)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated. Please log in.",
        )
    payload = decode_jwt(token)
    if payload is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired. Please log in again.",
        )
    return payload["sub"]


# ─────────────────────────────────────────
# POST /auth/signup
# ─────────────────────────────────────────

@router.post("/signup", status_code=status.HTTP_201_CREATED)
async def signup(data: SignupRequest):
    """
    Registers a new user and sends a 6-digit OTP to <roll_number>@vce.ac.in.
    """
    try:
        return await auth_service.signup(data)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except RuntimeError as e:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(e))


# ─────────────────────────────────────────
# POST /auth/verify-otp
# ─────────────────────────────────────────

@router.post("/verify-otp", status_code=status.HTTP_200_OK)
async def verify_otp(data: OTPVerifyRequest):
    """
    Verifies the OTP using roll number. On success, promotes pending user to users table.
    """
    try:
        return await auth_service.verify_otp(data.roll_number, data.otp)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


# ─────────────────────────────────────────
# POST /auth/login
# ─────────────────────────────────────────

@router.post("/login", status_code=status.HTTP_200_OK)
async def login(data: LoginRequest, request: Request, response: Response):
    """
    Authenticates a verified user by roll number.
    Sets the JWT as an HttpOnly cookie — the browser sends it automatically
    on all subsequent requests. No token handling needed on the frontend.
    Records the login session (IP, browser, device, OS) and computes login streak.
    """
    # Extract client IP and user-agent for session tracking
    ip_address = request.headers.get("X-Forwarded-For") or (
        request.client.host if request.client else None
    )
    user_agent_string = request.headers.get("User-Agent")

    try:
        result = await auth_service.login(
            data.roll_number,
            data.password,
            ip_address=ip_address,
            user_agent_string=user_agent_string,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(e))

    from core.config import settings
    response.set_cookie(
        key=COOKIE_NAME,
        value=result["access_token"],
        httponly=True,       # JS cannot read this cookie — XSS safe
        samesite=settings.COOKIE_SAMESITE,
        secure=settings.COOKIE_SECURE,
        max_age=COOKIE_MAX_AGE,
        path="/",
    )
    return {
        "message": "Login successful.",
        "full_name": result.get("full_name"),
        "login_stats": result.get("login_stats", {}),
    }


# ─────────────────────────────────────────
# POST /auth/logout
# ─────────────────────────────────────────

@router.post("/logout", status_code=status.HTTP_200_OK)
async def logout(request: Request, response: Response):
    """
    Clears the access_token cookie, effectively logging the user out.
    """
    token = request.cookies.get(COOKIE_NAME)
    if token:
        try:
            payload = decode_jwt(token)
            if payload and "sub" in payload:
                user_id = payload["sub"]
                from services.login_service import record_logout
                record_logout(user_id)
        except Exception as e:
            logger.warning(f"Failed to record session logout: {e}")

    from core.config import settings
    response.delete_cookie(
        key=COOKIE_NAME,
        path="/",
        httponly=True,
        samesite=settings.COOKIE_SAMESITE,
        secure=settings.COOKIE_SECURE,
    )
    return {"message": "Logged out successfully."}


# ─────────────────────────────────────────
# GET /auth/me
# ─────────────────────────────────────────

@router.get("/me", status_code=status.HTTP_200_OK)
async def get_me(user_id: str = Depends(get_current_user_id)):
    """
    Returns the logged-in user's profile and linked platform usernames.

    The frontend calls this right after login:
      - If profile_complete is False → redirect to /profile/setup (show the 3 textboxes)
      - If profile_complete is True  → redirect to /dashboard
    """
    try:
        return await auth_service.get_profile(user_id)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


# ─────────────────────────────────────────
# POST /auth/platforms
# ─────────────────────────────────────────

@router.post("/platforms", status_code=status.HTTP_200_OK)
async def save_platforms(
    data: PlatformUsernamesRequest,
    user_id: str = Depends(get_current_user_id),
):
    """
    Saves or updates the user's coding platform usernames (LeetCode, Codeforces, GitHub).
    Authentication is read automatically from the access_token cookie.
    """
    try:
        return await auth_service.save_platform_usernames(user_id, data)
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


# ─────────────────────────────────────────
# POST /auth/forgot-password
# ─────────────────────────────────────────

@router.post("/forgot-password", status_code=status.HTTP_200_OK)
async def forgot_password(data: ForgotPasswordRequest):
    """
    Sends a 6-digit password-reset OTP to <roll_number>@vce.ac.in.
    Always returns the same message regardless of whether the roll number exists
    (prevents user enumeration).
    """
    try:
        return await auth_service.forgot_password(data.roll_number)
    except RuntimeError as e:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(e))


# ─────────────────────────────────────────
# POST /auth/reset-password
# ─────────────────────────────────────────

@router.post("/reset-password", status_code=status.HTTP_200_OK)
async def reset_password(data: ResetPasswordRequest):
    """
    Verifies the password-reset OTP and sets the new password.
    Requires: roll_number, otp, new_password, confirm_password.
    """
    try:
        return await auth_service.reset_password(
            data.roll_number, data.otp, data.new_password
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


# ─────────────────────────────────────────
# POST /auth/sync/{platform} — manual resync
# ─────────────────────────────────────────

@router.post("/sync/{platform}", status_code=status.HTTP_200_OK)
async def sync_platform(
    platform: str,
    user_id: str = Depends(get_current_user_id),
):
    """
    Triggers an immediate sync for the given platform (github | leetcode | codeforces).
    The user must have a username saved for the specified platform.
    """
    from core.db_client import get_db
    from services.platform_sync import github_sync, leetcode_sync, codeforces_sync
    from services.developer_score import compute_developer_score

    if platform not in ("github", "leetcode", "codeforces"):
        raise HTTPException(status_code=400, detail="Invalid platform. Must be github, leetcode, or codeforces.")

    db = get_db()
    acct_resp = (
        db.table("platform_accounts")
        .select("username")
        .eq("user_id", user_id)
        .eq("platform", platform)
        .execute()
    )
    if not acct_resp.data:
        raise HTTPException(status_code=404, detail=f"No {platform} account linked. Please add a username first.")

    username = acct_resp.data[0]["username"]
    sync_fn = {
        "github": github_sync.sync_github_user,
        "leetcode": leetcode_sync.sync_leetcode_user,
        "codeforces": codeforces_sync.sync_codeforces_user,
    }[platform]

    try:
        result = await sync_fn(user_id, username)
        try:
            compute_developer_score(user_id)
        except Exception as score_err:
            logger.warning(f"Developer score update failed after {platform} sync: {score_err}")
        return {"message": f"{platform} synced successfully.", "result": result}
    except Exception as e:
        logger.error(f"[{platform}] sync_platform route error for user {user_id}: {type(e).__name__}: {e}")
        raise HTTPException(status_code=502, detail=f"{platform} sync failed: {type(e).__name__}: {str(e)}")
