from pydantic import BaseModel, model_validator, Field
from typing import Optional


class SignupRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=100)
    roll_number: str = Field(..., min_length=5, max_length=30)
    college: str = Field(..., min_length=2, max_length=100)
    branch: Optional[str] = None
    graduation_year: Optional[int] = None
    password: str = Field(..., min_length=8)
    confirm_password: str

    @model_validator(mode="after")
    def passwords_match(self):
        if self.password != self.confirm_password:
            raise ValueError("password and confirm_password do not match")
        return self

    @property
    def email(self) -> str:
        return f"{self.roll_number}@vce.ac.in"


class OTPVerifyRequest(BaseModel):
    roll_number: str = Field(..., min_length=5, max_length=30)
    otp: str = Field(..., min_length=6, max_length=6)


class LoginRequest(BaseModel):
    roll_number: str = Field(..., min_length=5, max_length=30)
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class PlatformUsernamesRequest(BaseModel):
    leetcode: Optional[str] = None
    codeforces: Optional[str] = None
    github: Optional[str] = None


class ForgotPasswordRequest(BaseModel):
    roll_number: str = Field(..., min_length=5, max_length=30)


class ResetPasswordRequest(BaseModel):
    roll_number: str = Field(..., min_length=5, max_length=30)
    otp: str = Field(..., min_length=6, max_length=6)
    new_password: str = Field(..., min_length=8)
    confirm_password: str

    @model_validator(mode="after")
    def passwords_match(self):
        if self.new_password != self.confirm_password:
            raise ValueError("new_password and confirm_password do not match")
        return self
