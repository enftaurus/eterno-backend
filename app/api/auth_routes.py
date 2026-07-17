from fastapi import APIRouter, HTTPException, Depends, Request, Response, status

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
async def login(data: LoginRequest, response: Response):
    """
    Authenticates a verified user by roll number.
    Sets the JWT as an HttpOnly cookie — the browser sends it automatically
    on all subsequent requests. No token handling needed on the frontend.
    """
    try:
        result = await auth_service.login(data.roll_number, data.password)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(e))

    response.set_cookie(
        key=COOKIE_NAME,
        value=result["access_token"],
        httponly=True,       # JS cannot read this cookie — XSS safe
        samesite="lax",      # sent on same-site requests + top-level navigations
        secure=False,        # set to True in production (HTTPS only)
        max_age=COOKIE_MAX_AGE,
        path="/",
    )
    return {"message": "Login successful."}


# ─────────────────────────────────────────
# POST /auth/logout
# ─────────────────────────────────────────

@router.post("/logout", status_code=status.HTTP_200_OK)
async def logout(response: Response):
    """
    Clears the access_token cookie, effectively logging the user out.
    """
    response.delete_cookie(key=COOKIE_NAME, path="/")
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
